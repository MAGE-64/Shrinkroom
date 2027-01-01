import Foundation
@main struct VerifyPublicUpdater {
  static func main() async throws {
    let old=ReleaseVersion("0.7.4")!,same=ReleaseVersion("0.7.5")!,next=ReleaseVersion("0.7.6")!
    let name="Shrinkroom-0.7.5-macOS-arm64.dmg"
    let h=String(repeating:"a",count:64),data=Data((h+"  "+name+"\n").utf8)
    let latest="https://github.com/MAGE-64/Shrinkroom/releases/tag/v0.7.5"
    precondition(PublicUpdate.latestTag(code:302,location:latest)=="v0.7.5")
    for x in [
      latest+"?x=1",latest+"#frag",latest+"/",latest.replacingOccurrences(of:"https:",with:"http:"),
      latest.replacingOccurrences(of:"github.com",with:"github.com.evil.test"),
      latest.replacingOccurrences(of:"MAGE-64",with:"other"),
      latest.replacingOccurrences(of:"0.7.5",with:"0.7.5-rc.1"),
      latest.replacingOccurrences(of:"0.7.5",with:"00.7.5"),
      latest.replacingOccurrences(of:"0.7.5",with:"0.7.5%2f..%2f0.8.0"),
      latest.replacingOccurrences(of:"github.com",with:"github.com:443"),
      latest.replacingOccurrences(of:"github.com",with:"user@github.com")
    ] {precondition(PublicUpdate.latestTag(code:302,location:x)==nil,x)}
    precondition(PublicUpdate.latestTag(code:200,location:latest)==nil)
    precondition(PublicUpdate.latestTag(code:403,location:latest)==nil)
    precondition(PublicUpdate.sha(data,name:name)==h)
    precondition(PublicUpdate.sha(data+data,name:name)==nil)
    precondition(PublicUpdate.sha(Data(("xyz  "+name).utf8),name:name)==nil)
    precondition(PublicUpdate.sha(Data((h+"  Other-"+name).utf8),name:name)==nil)
    precondition(PublicUpdate.sha(Data(repeating:97,count:PublicUpdate.maxManifest+1),name:name)==nil)
    precondition(PublicUpdate.assetURL("v0.7.5","../"+name)==nil)
    precondition(PublicUpdate.assetURL("v0.7.5","Shrinkroom-0.7.5-Windows.exe")==nil)
    let src=PublicUpdate.assetURL("v0.7.5",name)!
    let validCDN=URL(string:"https://release-assets.githubusercontent.com/github-production-release-asset/1519638004/0d802338-43c1-4b30-8330-9f017f47eaad?a=b")!
    precondition(PublicUpdate.redirect(from:src,to:validCDN))
    precondition(!PublicUpdate.redirect(from:PublicUpdate.latest,to:validCDN))
    precondition(!PublicUpdate.redirect(from:validCDN,to:src))
    precondition(!PublicUpdate.redirect(from:src,to:URL(string:validCDN.absoluteString.replacingOccurrences(of:"1519638004",with:"123"))!))
    precondition(!PublicUpdate.redirect(from:src,to:URL(string:validCDN.absoluteString.replacingOccurrences(of:"https:",with:"http:"))!))
    precondition(!PublicUpdate.redirect(from:src,to:URL(string:validCDN.absoluteString.replacingOccurrences(of:"release-assets.githubusercontent.com",with:"example.com"))!))
    precondition(PublicUpdate.release(tag:"v0.7.5",sha:h,size:10,current:old).0 == .available("v0.7.5"))
    precondition(PublicUpdate.release(tag:"v0.7.5",sha:h,size:10,current:same).0 == .current)
    precondition(PublicUpdate.release(tag:"v0.7.5",sha:h,size:10,current:next).0 == .current)
    precondition(PublicUpdate.release(tag:"v0.7.5",sha:h,size:0,current:old).0 == .noPublishedRelease)
    precondition(PublicUpdate.release(tag:"v0.7.5",sha:h,size:PublicUpdate.maxBytes+1,current:old).0 == .noPublishedRelease)
    print("PASS pure: strict repository/semver/origin redirects; checksum uniqueness/limits; source-only, no downgrade, size limits, REST403 independent")
    guard CommandLine.arguments.contains("--online") else{return}
    let s=URLSession(configuration:PublicUpdate.configuration(asset:false),delegate:PublicRedirectGuard(),delegateQueue:nil)
    let start=Date()
    let (result,candidate)=await PublicUpdate.check(s,current:old,currentText:"0.7.4")
    print("Online old result",result,Date().timeIntervalSince(start))
    guard result == .available("v0.7.5"),let a=candidate?.asset,let digest=a.checkedSHA,let u=PublicUpdate.assetURL("v0.7.5",a.name) else{throw NSError(domain:"public check",code:1)}
    precondition(digest=="74e317817a6efbe35267d11057b5545ef613e10fcf8a3ca59ce0728d4b96cca7" && a.size==95778237)
    let (now,_)=await PublicUpdate.check(s,current:same,currentText:"0.7.5");precondition(now == .current)
    let (future,_)=await PublicUpdate.check(s,current:next,currentText:"0.7.6");precondition(future == .current)
    s.finishTasksAndInvalidate()
    print("PASS live public: old/new/current, 95778237 bytes SHA-256 verified via manifest")
    if let index=CommandLine.arguments.firstIndex(of:"--download"),CommandLine.arguments.indices.contains(index+1) {
      let dest=URL(fileURLWithPath:CommandLine.arguments[index+1]);precondition(!FileManager.default.fileExists(atPath:dest.path))
      let began=Date()
      let ok=await withCheckedContinuation { (cont:CheckedContinuation<Bool,Never>) in
        let d=PublicDownloadGuard(expected:u,size:a.size,sha:digest,dest:dest){good in cont.resume(returning:good)}
        let downloads=URLSession(configuration:PublicUpdate.configuration(asset:true),delegate:d,delegateQueue:nil)
        downloads.downloadTask(with:PublicUpdate.request(u,method:"GET",current:"0.7.4")).resume()
        downloads.finishTasksAndInvalidate()
      }
      precondition(ok);print("PASS live public download",a.size,"bytes",Date().timeIntervalSince(began),"seconds")
    }
  }
}
