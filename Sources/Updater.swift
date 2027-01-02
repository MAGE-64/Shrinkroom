import Foundation
import SwiftUI
import AppKit
import Security
import CryptoKit

struct ReleaseVersion: Comparable {
  let numbers: [Int]
  let prerelease: [String]
  init?(_ input: String) {
    let raw = input.hasPrefix("v") || input.hasPrefix("V") ? String(input.dropFirst()) : input
    let noBuild = raw.split(separator:"+",maxSplits:1,omittingEmptySubsequences:false)
    guard noBuild.count==1 || (!noBuild[1].isEmpty && noBuild[1].range(of:"^[0-9A-Za-z.-]+$",options:.regularExpression) != nil) else{return nil}
    let pieces = noBuild[0].split(separator:"-",maxSplits:1,omittingEmptySubsequences:false)
    let core = pieces[0].split(separator:".",omittingEmptySubsequences:false)
    guard core.count==3 else{return nil}
    let ints=core.compactMap { x -> Int? in
      guard x.range(of:"^(0|[1-9][0-9]{0,5})$",options:.regularExpression) != nil else{return nil}
      return Int(x)
    }
    guard ints.count==3 else{return nil}
    let pre = pieces.count==2 ? pieces[1].split(separator:".",omittingEmptySubsequences:false).map(String.init):[]
    if pieces.count==2 {
      guard !pre.isEmpty,pre.allSatisfy({!$0.isEmpty && $0.range(of:"^[0-9A-Za-z-]+$",options:.regularExpression) != nil}) else{return nil}
    }
    self.numbers=ints;self.prerelease=pre
  }
  static func <(lhs:Self,rhs:Self)->Bool {
    if lhs.numbers != rhs.numbers {return lhs.numbers.lexicographicallyPrecedes(rhs.numbers)}
    if lhs.prerelease.isEmpty != rhs.prerelease.isEmpty {return !lhs.prerelease.isEmpty}
    for (a,b) in zip(lhs.prerelease,rhs.prerelease) where a != b {
      if let ai=Int(a),let bi=Int(b){return ai<bi}
      if Int(a) != nil && Int(b)==nil{return true}
      if Int(a)==nil && Int(b) != nil{return false}
      return a<b
    }
    return lhs.prerelease.count<rhs.prerelease.count
  }
}
struct GitHubUpdateAsset:Decodable {
  let id:Int64
  let name:String
  let size:Int64
  let state:String
  let digest:String?
  var checkedSHA:String? {
    guard let digest, digest.hasPrefix("sha256:") else{return nil}
    let sha=String(digest.dropFirst(7)).lowercased()
    return sha.range(of:"^[0-9a-f]{64}$",options:.regularExpression) != nil ? sha:nil
  }
  var qualified:Bool {
    size>0 && size<=1_500_000_000 && state=="uploaded" && checkedSHA != nil &&
    name.range(of:"^Shrinkroom-[0-9]+\\.[0-9]+\\.[0-9]+(?:-[A-Za-z0-9.-]+)?-macOS-arm64\\.dmg$",options:[.regularExpression,.caseInsensitive]) != nil
  }
}
struct GitHubUpdateRelease:Decodable {
  let tag_name:String
  let html_url:String
  let body:String?
  let draft:Bool
  let prerelease:Bool
  let assets:[GitHubUpdateAsset]
  var version:ReleaseVersion? {ReleaseVersion(tag_name)}
  var asset:GitHubUpdateAsset? {
    let expected="shrinkroom-"+tag_name.trimmingCharacters(in:CharacterSet(charactersIn:"vV")).lowercased()+"-macos-arm64.dmg"
    return assets.first{$0.qualified && $0.name.lowercased()==expected}
  }
}
enum UpdateOutcome: Equatable {
  case noPublishedRelease, current, available(String), privateOrMissing, unauthorized, rateLimited, failed
}
enum UpdateSelection {
  static func newest(_ releases:[GitHubUpdateRelease],current:ReleaseVersion,includePreview:Bool)->(UpdateOutcome,GitHubUpdateRelease?) {
    let valid=releases.filter{ !$0.draft && $0.version != nil && $0.asset != nil && (includePreview || (!$0.prerelease && $0.version!.prerelease.isEmpty)) }
    guard let latest=valid.max(by:{$0.version! < $1.version!}) else{return (.noPublishedRelease,nil)}
    return current < latest.version! ? (.available(latest.tag_name),latest):(.current,nil)
  }
  static func response(data:Data?,httpStatus:Int?,networkError:Bool,current:ReleaseVersion,includePreview:Bool)->(UpdateOutcome,GitHubUpdateRelease?) {
    guard !networkError,let code=httpStatus else{return (.failed,nil)}
    guard code==200 else{return (status(code),nil)}
    guard let data,data.count<5_000_000,let list=try? JSONDecoder().decode([GitHubUpdateRelease].self,from:data) else{return (.failed,nil)}
    return newest(list,current:current,includePreview:includePreview)
  }
  static func status(_ code:Int)->UpdateOutcome {
    switch code {
    case 401: return .unauthorized
    case 403,429: return .rateLimited
    case 404: return .privateOrMissing
    default: return .failed
    }
  }
}
// Limit redirects to the fixed GitHub API origin, and to known release-asset
// hosts while downloading. Credentials are stripped before a cross-host redirect.
final class UpdateRedirectGuard:NSObject,URLSessionTaskDelegate,@unchecked Sendable {
  let asset:Bool
  init(asset:Bool){self.asset=asset}
  func urlSession(_ session:URLSession,task:URLSessionTask,willPerformHTTPRedirection response:HTTPURLResponse,
                  newRequest request:URLRequest,completionHandler:@escaping (URLRequest?)->Void) {
    guard let u=request.url,u.scheme=="https",u.user==nil,u.password==nil else{completionHandler(nil);return}
    if u.host=="api.github.com" {
      completionHandler(u.path.lowercased().hasPrefix("/repos/"+UpdateService.repo.lowercased()+"/") ? request:nil);return
    }
    let allowed=["release-assets.githubusercontent.com","objects.githubusercontent.com","github.com"]
    guard asset,let host=u.host,allowed.contains(host) else{completionHandler(nil);return}
    var safe=request;safe.setValue(nil,forHTTPHeaderField:"Authorization");completionHandler(safe)
  }
}
// Public GitHub release pages/assets are independent of the anonymous REST API.
// There is exactly one fixed repository, exact stable SemVer and exact asset names.
enum PublicUpdate {
  static let base="https://github.com/MAGE-64/Shrinkroom/releases/"
  static let latest=URL(string:base+"latest")!
  static let maxBytes:Int64=1_500_000_000
  static let maxManifest=16_384
  static func clean(_ u:URL)->Bool {
    u.scheme=="https" && u.user==nil && u.password==nil && u.port==nil && u.fragment==nil
  }
  static func tag(_ u:URL)->String? {
    guard clean(u),u.host=="github.com",u.query==nil,
      let c=URLComponents(url:u,resolvingAgainstBaseURL:false),
      c.percentEncodedPath.hasPrefix("/MAGE-64/Shrinkroom/releases/tag/") else{return nil}
    let s=String(c.percentEncodedPath.dropFirst("/MAGE-64/Shrinkroom/releases/tag/".count))
    guard s.range(of:"^v(0|[1-9][0-9]{0,5})\\.(0|[1-9][0-9]{0,5})\\.(0|[1-9][0-9]{0,5})$",options:.regularExpression) != nil,
      ReleaseVersion(s) != nil else{return nil}
    return s
  }
  static func assetName(_ tag:String)->String {"Shrinkroom-"+String(tag.dropFirst())+"-macOS-arm64.dmg"}
  static func assetURL(_ tag:String,_ name:String)->URL? {
    guard let u=URL(string:base+"tag/"+tag),Self.tag(u)==tag,
      name=="SHA256SUMS.txt" || name==assetName(tag) else{return nil}
    return URL(string:base+"download/"+tag+"/"+name)
  }
  static func originAsset(_ u:URL)->Bool {
    guard clean(u),u.host=="github.com",u.query==nil,
      let c=URLComponents(url:u,resolvingAgainstBaseURL:false) else{return false}
    let p=c.percentEncodedPath.split(separator:"/",omittingEmptySubsequences:false)
    guard p.count==7,p[0]=="",p[1]=="MAGE-64",p[2]=="Shrinkroom",p[3]=="releases",p[4]=="download" else{return false}
    return assetURL(String(p[5]),String(p[6]))==u
  }
  static func releaseCDN(_ u:URL)->Bool {
    guard clean(u),u.host=="release-assets.githubusercontent.com",u.query != nil,
      let c=URLComponents(url:u,resolvingAgainstBaseURL:false) else{return false}
    // Fixed numeric repository ID verified from the official GitHub release asset redirects.
    return c.percentEncodedPath.range(of:"^/github-production-release-asset/1519638004/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$",options:.regularExpression) != nil
  }
  static func redirect(from:URL,to:URL)->Bool {originAsset(from) && releaseCDN(to)}
  static func responseURL(_ u:URL?,expected:URL)->Bool {guard let u else{return false};return u==expected || releaseCDN(u)}
  static func sha(_ bytes:Data,name:String)->String? {
    guard bytes.count>0,bytes.count<=maxManifest,let text=String(data:bytes,encoding:.utf8),!text.contains("\u{0000}") else{return nil}
    var matches=[String]()
    for line in text.split(whereSeparator: { $0.isNewline }) {
      // GNU/BSD shasum output; reject ambiguity, duplicate, additional paths for the selected installer.
      let pieces=line.split(whereSeparator:{$0.isWhitespace})
      if pieces.count==2 {
        let n=String(pieces[1]);let file=n.hasPrefix("*") ? String(n.dropFirst()):n
        if file==name {
          let digest=String(pieces[0]).lowercased()
          guard digest.range(of:"^[0-9a-f]{64}$",options:.regularExpression) != nil else{return nil}
          matches.append(digest)
        }
      }
    }
    return matches.count==1 ? matches[0]:nil
  }
  static func latestTag(code:Int,location:String?)->String? {
    guard [301,302,303,307,308].contains(code),let location,let u=URL(string:location) else{return nil}
    return tag(u)
  }
  static func release(tag:String,sha:String,size:Int64,current:ReleaseVersion)->(UpdateOutcome,GitHubUpdateRelease?) {
    guard let page=URL(string:base+"tag/"+tag),Self.tag(page)==tag,let v=ReleaseVersion(tag),
      size>0,size<=maxBytes,sha.range(of:"^[0-9a-f]{64}$",options:.regularExpression) != nil else{return (.noPublishedRelease,nil)}
    guard current<v else{return (.current,nil)}
    let a=GitHubUpdateAsset(id:0,name:assetName(tag),size:size,state:"uploaded",digest:"sha256:"+sha)
    return (.available(tag),GitHubUpdateRelease(tag_name:tag,html_url:page.absoluteString,body:nil,draft:false,prerelease:false,assets:[a]))
  }
  static func request(_ u:URL,method:String,current:String)->URLRequest {
    var r=URLRequest(url:u,cachePolicy:.reloadIgnoringLocalCacheData,timeoutInterval:20)
    r.httpMethod=method;r.setValue("Shrinkroom/"+current,forHTTPHeaderField:"User-Agent")
    r.setValue("application/octet-stream",forHTTPHeaderField:"Accept");return r
  }
  static func check(_ session:URLSession,current:ReleaseVersion,currentText:String) async ->(UpdateOutcome,GitHubUpdateRelease?) {
    do {
      let (_,rr)=try await session.data(for:request(latest,method:"HEAD",current:currentText))
      guard let r=rr as? HTTPURLResponse,r.url==latest else{return (.failed,nil)}
      if r.statusCode==404 || ([301,302,303,307,308].contains(r.statusCode) && r.value(forHTTPHeaderField:"Location")=="https://github.com/MAGE-64/Shrinkroom/releases"){return (.noPublishedRelease,nil)}
      guard let t=latestTag(code:r.statusCode,location:r.value(forHTTPHeaderField:"Location")) else{return (.failed,nil)}
      guard let manifest=assetURL(t,"SHA256SUMS.txt"),let installer=assetURL(t,assetName(t)) else{return (.failed,nil)}
      let (stream,mr)=try await session.bytes(for:request(manifest,method:"GET",current:currentText))
      guard let m=mr as? HTTPURLResponse,responseURL(m.url,expected:manifest) else{return (.failed,nil)}
      if m.statusCode==404{return (.noPublishedRelease,nil)}
      guard m.statusCode==200 else{return (.failed,nil)}
      guard m.expectedContentLength>0,m.expectedContentLength<=Int64(maxManifest) else{return (.noPublishedRelease,nil)}
      var manifestData=Data();for try await b in stream {
        guard manifestData.count<maxManifest else{return (.noPublishedRelease,nil)}
        manifestData.append(b)
      }
      guard manifestData.count==Int(m.expectedContentLength),let h=sha(manifestData,name:assetName(t)) else{return (.noPublishedRelease,nil)}
      let (_,ar)=try await session.data(for:request(installer,method:"HEAD",current:currentText))
      guard let a=ar as? HTTPURLResponse,responseURL(a.url,expected:installer) else{return (.failed,nil)}
      if a.statusCode==404{return (.noPublishedRelease,nil)}
      guard a.statusCode==200 else{return (.failed,nil)}
      return release(tag:t,sha:h,size:a.expectedContentLength,current:current)
    }catch{return (.failed,nil)}
  }
  static func configuration(asset:Bool)->URLSessionConfiguration {
    let c=URLSessionConfiguration.ephemeral;c.timeoutIntervalForRequest=20;c.timeoutIntervalForResource=asset ? 600:60
    c.httpShouldSetCookies=false;c.urlCache=nil;c.urlCredentialStorage=nil;return c
  }
}
class PublicRedirectGuard:NSObject,URLSessionTaskDelegate,@unchecked Sendable {
  func urlSession(_ session:URLSession,task:URLSessionTask,willPerformHTTPRedirection response:HTTPURLResponse,
                  newRequest request:URLRequest,completionHandler:@escaping (URLRequest?)->Void) {
    guard let from=response.url,let to=request.url,PublicUpdate.redirect(from:from,to:to) else{completionHandler(nil);return}
    var safe=request;safe.setValue(nil,forHTTPHeaderField:"Authorization");completionHandler(safe)
  }
}
final class PublicDownloadGuard:PublicRedirectGuard,URLSessionDownloadDelegate,@unchecked Sendable {
  let expected:URL;let size:Int64;let sha:String;let dest:URL;let done:(Bool)->Void
  private var valid=false
  init(expected:URL,size:Int64,sha:String,dest:URL,done:@escaping (Bool)->Void){
    self.expected=expected;self.size=size;self.sha=sha;self.dest=dest;self.done=done
  }
  func urlSession(_ session:URLSession,downloadTask:URLSessionDownloadTask,didWriteData bytesWritten:Int64,totalBytesWritten:Int64,totalBytesExpectedToWrite:Int64){
    if totalBytesWritten>size || totalBytesWritten>PublicUpdate.maxBytes || (totalBytesExpectedToWrite>0 && totalBytesExpectedToWrite != size){downloadTask.cancel()}
  }
  func urlSession(_ session:URLSession,downloadTask:URLSessionDownloadTask,didFinishDownloadingTo location:URL){
    guard let h=downloadTask.response as? HTTPURLResponse,h.statusCode==200,
      PublicUpdate.responseURL(h.url,expected:expected) else{return}
    do {
      let actualSize=(try FileManager.default.attributesOfItem(atPath:location.path)[.size] as? NSNumber)?.int64Value
      guard actualSize==size,size<=PublicUpdate.maxBytes else{return}
      let f=try FileHandle(forReadingFrom:location);defer{try? f.close()}
      var hash=SHA256();while let bytes=try f.read(upToCount:1_048_576),!bytes.isEmpty {hash.update(data:bytes)}
      guard hash.finalize().map({String(format:"%02x",$0)}).joined()==sha,!FileManager.default.fileExists(atPath:dest.path) else{return}
      try FileManager.default.moveItem(at:location,to:dest);valid=true
    }catch{}
  }
  func urlSession(_ session:URLSession,task:URLSessionTask,didCompleteWithError error:Error?){done(valid && error==nil)}
}

final class UpdateService:ObservableObject {
  static let repo="MAGE-64/Shrinkroom"
  private let defaults=UserDefaults.standard
  private let service="org.shrinkroom.update.github"
  private let prefix="Shrinkroom.Updates."
  private var checkSession:URLSession?
  private var downloadSession:URLSession?
  @Published var automatic:Bool
  @Published var includePreview:Bool
  @Published var privateAccess:Bool
  @Published var checking=false
  @Published var downloading=false
  @Published var outcome:UpdateOutcome?
  @Published var release:GitHubUpdateRelease?
  @Published var checkedDate:Date?
  @Published var noticeZH=""
  @Published var noticeEN=""
  var currentVersion:String {Bundle.main.object(forInfoDictionaryKey:"CFBundleShortVersionString") as? String ?? "0.0.0"}
  init() {
    let d=UserDefaults.standard
    automatic=d.bool(forKey:"Shrinkroom.Updates.automatic")
    includePreview=d.bool(forKey:"Shrinkroom.Updates.preview")
    privateAccess=d.bool(forKey:"Shrinkroom.Updates.privateAccess")
    checkedDate=d.object(forKey:"Shrinkroom.Updates.lastCheck") as? Date
  }
  func setAutomatic(_ enabled:Bool) {
    automatic=enabled;defaults.set(enabled,forKey:prefix+"automatic")
    if enabled {checkIfDue()}
    else if checking {checkSession?.invalidateAndCancel();checkSession=nil;checking=false}
  }
  func setPreview(_ enabled:Bool) {
    includePreview=enabled;defaults.set(enabled,forKey:prefix+"preview");release=nil;outcome=nil
  }
  func checkIfDue() {
    guard automatic, !checking, Date().timeIntervalSince(checkedDate ?? .distantPast)>=86400 else{return}
    check()
  }
  private func query()->[String:Any] {
    [kSecClass as String:kSecClassGenericPassword,kSecAttrService as String:service,kSecAttrAccount as String:Self.repo]
  }
  private func token()->String? {
    guard privateAccess else{return nil}
    var q=query();q[kSecReturnData as String]=true;q[kSecMatchLimit as String]=kSecMatchLimitOne
    var result:CFTypeRef?
    guard SecItemCopyMatching(q as CFDictionary,&result)==errSecSuccess,let data=result as? Data else{return nil}
    return String(data:data,encoding:.utf8)
  }
  func configurePrivateToken(english:Bool) {
    guard !checking,!downloading else{return}
    let a=NSAlert();a.messageText=english ? "Private GitHub release access":"私有 GitHub 发行访问"
    a.informativeText=english ? "Use a fine-grained token restricted to this repository with Contents: Read-only. Store only in the macOS Keychain, not in settings or logs.":"请使用仅授权此仓库、Contents 只读权限的细粒度访问令牌。仅保存于 macOS 钥匙串，不写入设置或日志。"
    let field=NSSecureTextField(frame:NSRect(x:0,y:0,width:340,height:26));a.accessoryView=field
    a.addButton(withTitle:english ? "Save to Keychain":"保存到钥匙串");a.addButton(withTitle:english ? "Cancel":"取消")
    a.window.initialFirstResponder=field
    guard a.runModal() == .alertFirstButtonReturn else{return}
    let value=field.stringValue.trimmingCharacters(in:.whitespacesAndNewlines)
    field.stringValue=""
    guard value.count>=20,value.count<=300,!value.contains(where:{$0.isWhitespace}) else{
      noticeZH="令牌格式无效";noticeEN="Invalid token format";return
    }
    let data=Data(value.utf8);let q=query()
    var status=SecItemUpdate(q as CFDictionary,[kSecValueData as String:data] as CFDictionary)
    if status==errSecItemNotFound {var n=q;n[kSecValueData as String]=data;status=SecItemAdd(n as CFDictionary,nil)}
    if status==errSecSuccess {
      privateAccess=true;defaults.set(true,forKey:prefix+"privateAccess");noticeZH="已存入钥匙串，点击检查验证权限";noticeEN="Stored in Keychain; check to verify access"
    } else {noticeZH="钥匙串保存失败";noticeEN="Keychain save failed"}
  }
  func forgetPrivateToken() {
    guard !checking,!downloading else{return}
    let status=SecItemDelete(query() as CFDictionary)
    if status==errSecSuccess || status==errSecItemNotFound {
      privateAccess=false;defaults.set(false,forKey:prefix+"privateAccess")
      noticeZH="私有访问已清除";noticeEN="Private access cleared"
    } else {noticeZH="无法清除钥匙串记录";noticeEN="Unable to clear Keychain item"}
    release=nil;outcome=nil
  }
  private func request(_ url:URL,asset:Bool=false)->URLRequest? {
    guard url.scheme=="https",url.host=="api.github.com",url.path.hasPrefix("/repos/"+Self.repo+"/") else{return nil}
    var r=URLRequest(url:url,cachePolicy:.reloadIgnoringLocalCacheData,timeoutInterval:20)
    r.setValue(asset ? "application/octet-stream":"application/vnd.github+json",forHTTPHeaderField:"Accept")
    r.setValue("2022-11-28",forHTTPHeaderField:"X-GitHub-Api-Version")
    r.setValue("Shrinkroom/"+currentVersion,forHTTPHeaderField:"User-Agent")
    if privateAccess {guard let t=token() else{noticeZH="私有仓库访问未授权或钥匙串不可用";noticeEN="Private repo access not authorized or Keychain unavailable";return nil};r.setValue("Bearer "+t,forHTTPHeaderField:"Authorization")}
    return r
  }
  private func session(asset:Bool)->URLSession {
    let c=URLSessionConfiguration.ephemeral;c.timeoutIntervalForRequest=20;c.timeoutIntervalForResource=asset ? 600:30;c.httpShouldSetCookies=false;c.urlCache=nil
    return URLSession(configuration:c,delegate:UpdateRedirectGuard(asset:asset),delegateQueue:nil)
  }
  func check() {
    guard !checking,!downloading,let version=ReleaseVersion(currentVersion) else{return}
    noticeZH="";noticeEN="";release=nil;outcome=nil
    if !privateAccess {
      let s=URLSession(configuration:PublicUpdate.configuration(asset:false),delegate:PublicRedirectGuard(),delegateQueue:nil)
      checkSession=s;checking=true;let current=currentVersion
      Task { @MainActor [weak self] in
        let (result,candidate)=await PublicUpdate.check(s,current:version,currentText:current)
        guard let self,self.checkSession===s else{return}
        self.checking=false;self.outcome=result;self.release=candidate
        self.checkedDate=Date();self.defaults.set(self.checkedDate,forKey:self.prefix+"lastCheck")
        self.checkSession=nil;s.finishTasksAndInvalidate()
      }
      return
    }
    guard let url=URL(string:"https://api.github.com/repos/"+Self.repo+"/releases?per_page=30"),let r=request(url) else{return}
    checking=true;let preview=includePreview;let s=session(asset:false);checkSession=s
    s.dataTask(with:r){ [weak self,weak s] data,response,error in
      let (result,candidate)=UpdateSelection.response(data:data,httpStatus:(response as? HTTPURLResponse)?.statusCode,networkError:error != nil,current:version,includePreview:preview)
      DispatchQueue.main.async {
        guard let self,let s,self.checkSession===s else{return}
        self.checking=false;self.outcome=result;self.release=candidate
        self.checkedDate=Date();self.defaults.set(self.checkedDate,forKey:self.prefix+"lastCheck")
        self.checkSession=nil;s.finishTasksAndInvalidate()
      }
    }.resume()
  }
  func openRelease() {
    guard let text=release?.html_url,let u=URL(string:text),u.scheme=="https",u.host=="github.com",
      u.path.lowercased().hasPrefix("/"+Self.repo.lowercased()+"/releases/"),u.user==nil,u.password==nil else{return}
    NSWorkspace.shared.open(u)
  }
  // Download only on user action. The release asset must have a GitHub SHA-256
  // digest, exact product/arch/version naming, and expected bytes. Never execute
  // or replace an app automatically; Gatekeeper remains intact.
  func download(english:Bool) {
    guard !downloading,!checking,let candidate=release,let asset=candidate.asset,let sha=asset.checkedSHA else{return}
    if asset.id==0 {downloadPublic(candidate: candidate,asset:asset,sha:sha);return}
    guard privateAccess,let u=URL(string:"https://api.github.com/repos/"+Self.repo+"/releases/assets/"+String(asset.id)),let r=request(u,asset:true) else{return}
    let panel=NSSavePanel();panel.nameFieldStringValue=asset.name
    guard panel.runModal() == .OK,let dest=panel.url,!FileManager.default.fileExists(atPath:dest.path) else{return}
    downloading=true;noticeZH="正在下载并核对 SHA-256";noticeEN="Downloading and verifying SHA-256"
    let s=session(asset:true);downloadSession=s
    s.downloadTask(with:r){[weak self,weak s] tmp,response,error in
      var valid=false
      if error==nil,let tmp,let h=response as? HTTPURLResponse,h.statusCode==200 {
        do {
          let size=(try FileManager.default.attributesOfItem(atPath:tmp.path)[.size] as? NSNumber)?.int64Value
          guard size==asset.size else{throw CocoaError(.fileReadCorruptFile)}
          let handle=try FileHandle(forReadingFrom:tmp);defer{try? handle.close()}
          var hasher=SHA256()
          while let data=try handle.read(upToCount:1024*1024),!data.isEmpty {hasher.update(data:data)}
          let actual=hasher.finalize().map{String(format:"%02x",$0)}.joined()
          guard actual==sha,!FileManager.default.fileExists(atPath:dest.path) else{throw CocoaError(.fileWriteFileExists)}
          try FileManager.default.moveItem(at:tmp,to:dest)
          valid=true
        } catch {}
      }
      DispatchQueue.main.async {
        guard let self,let s,self.downloadSession===s else{return}
        self.downloading=false;self.downloadSession=nil
        self.noticeZH=valid ? "下载完成，SHA-256 一致；尚未安装，请核验签名":"下载未通过身份、大小或 SHA-256 核验，未安装"
        self.noticeEN=valid ? "Downloaded, SHA-256 verified. Not installed; verify the signature.":"Download failed identity, size, or SHA-256 verification. Not installed."
        s.finishTasksAndInvalidate()
      }
    }.resume()
  }
  private func downloadPublic(candidate:GitHubUpdateRelease,asset:GitHubUpdateAsset,sha:String){
    guard let u=PublicUpdate.assetURL(candidate.tag_name,asset.name),asset.size>0,asset.size<=PublicUpdate.maxBytes else{return}
    let panel=NSSavePanel();panel.nameFieldStringValue=asset.name
    guard panel.runModal() == .OK,let dest=panel.url,!FileManager.default.fileExists(atPath:dest.path) else{return}
    downloading=true;noticeZH="正在下载并核对 SHA-256";noticeEN="Downloading and verifying SHA-256"
    let delegate=PublicDownloadGuard(expected:u,size:asset.size,sha:sha,dest:dest){[weak self] valid in
      DispatchQueue.main.async {
        guard let self else{return}
        self.downloading=false;let s=self.downloadSession;self.downloadSession=nil
        self.noticeZH=valid ? "下载完成，SHA-256 一致；尚未安装，请核验签名":"下载未通过身份、大小或 SHA-256 核验，未安装"
        self.noticeEN=valid ? "Downloaded, SHA-256 verified. Not installed; verify the signature.":"Download failed identity, size, or SHA-256 verification. Not installed."
        s?.finishTasksAndInvalidate()
      }
    }
    let s=URLSession(configuration:PublicUpdate.configuration(asset:true),delegate:delegate,delegateQueue:nil)
    downloadSession=s
    s.downloadTask(with:PublicUpdate.request(u,method:"GET",current:currentVersion)).resume()
  }
  func message(english:Bool)->String {
    if checking{return english ? "Checking…":"正在检查更新…"}
    guard let outcome else{return english ? "No update check yet":"尚未检查更新"}
    switch outcome {
    case .noPublishedRelease:return english ? "No eligible published release":"没有符合条件的已发布版本"
    case .current:return english ? "You’re on the latest available release":"当前已是可用最新发布版本"
    case .available(let tag):return english ? "New release: "+tag:"发现新版本："+tag
    case .privateOrMissing:return english ? "Repository is private, missing or not accessible; check authorization":"仓库私有、不存在或无访问权限，请检查授权"
    case .unauthorized:return english ? "GitHub authorization invalid or expired":"GitHub 授权无效或过期"
    case .rateLimited:return english ? "GitHub rate limit or permission denied":"GitHub 限流或权限不足"
    case .failed:return english ? "Could not check: network or response error":"检查失败：网络或响应错误"
    }
  }
}
struct UpdatePanel:View {
  @ObservedObject var model:UpdateService
  let english:Bool
  func t(_ zh:String,_ en:String)->String{english ? en:zh}
  var body:some View {
    VStack(alignment:.leading,spacing:UIGrid.row) {
      HStack {
        Label(t("软件更新","Software updates"),systemImage:"arrow.triangle.2.circlepath").font(.system(size:13,weight:.semibold))
        Spacer()
        Toggle(t("自动检查更新","Check automatically"),isOn:Binding(get:{model.automatic},set:{model.setAutomatic($0)})).toggleStyle(.switch).controlSize(.small).font(.system(size:11))
      }
      Text(t("公开发布检查无需 GitHub 登录或令牌；开启后启动时每日最多检查一次，不自动下载或安装。","Public release checks need no GitHub login or token. Automatic checks run at launch at most once a day; no automatic downloads or installs.")).font(.system(size:11)).foregroundStyle(.secondary)
      HStack {
        Text(t("当前版本：","Current version: ")+model.currentVersion).font(.system(size:13))
        Spacer()
        Button(t("检查更新","Check now")){model.check()}.disabled(model.checking || model.downloading)
      }
      HStack {
        Toggle(t("包括预发布版（仅私库）","Include prereleases (private only)"),isOn:Binding(get:{model.includePreview},set:{model.setPreview($0)})).font(.system(size:11)).disabled(!model.privateAccess || model.checking || model.downloading)
        Spacer()
        Button(model.privateAccess ? t("更换私有授权…","Replace private access…"):t("可选：私有仓库授权…","Optional: authorize private repo…")){model.configurePrivateToken(english:english)}.disabled(model.checking || model.downloading)
        if model.privateAccess {Button(t("恢复公开检查并清除授权","Use public & clear access")){model.forgetPrivateToken()}.disabled(model.checking || model.downloading)}
      }
      Text(model.message(english:english)).font(.system(size:13))
      if let date=model.checkedDate {Text(t("最近检查：","Last checked: ")+date.formatted(date:.numeric,time:.shortened)).font(.system(size:11)).foregroundStyle(.secondary)}
      if let release=model.release {
        if let body=release.body,!body.isEmpty {Text(String(body.prefix(1000))).font(.system(size:11)).foregroundStyle(.secondary).textSelection(.enabled)}
        HStack {
          Spacer()
          Button(t("查看发布页","Release page")){model.openRelease()}
          if release.asset != nil {Button(t("下载并校验","Download & verify")){model.download(english:english)}.disabled(model.downloading || model.checking)}
        }
        if release.asset==nil {Text(t("没有符合版本及SHA-256要求的安装包","No installer meets version and SHA-256 requirements")).font(.system(size:11)).foregroundStyle(.secondary)}
      }
      if !(english ? model.noticeEN:model.noticeZH).isEmpty {Text(english ? model.noticeEN:model.noticeZH).font(.system(size:11)).foregroundStyle(.secondary)}
      HStack { Spacer(); Text("Created by MAGE64").font(.system(size:11)).foregroundStyle(.secondary) }
    }
  }
}
