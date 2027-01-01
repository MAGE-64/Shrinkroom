import Foundation
final class FakePublicProtocol:URLProtocol,@unchecked Sendable {
  static let modeKey="FakePublicTestMode"
  override class func canInit(with request:URLRequest)->Bool {true}
  override class func canonicalRequest(for request:URLRequest)->URLRequest{request}
  override func startLoading(){
    guard let u=request.url else{return}
    let scenario=UserDefaults.standard.string(forKey:Self.modeKey) ?? ""
    // Never allow API or authorization through this injected transport.
    precondition(u.host=="github.com")
    precondition(request.value(forHTTPHeaderField:"Authorization")==nil)
    let name="Shrinkroom-0.7.5-macOS-arm64.dmg"
    var code=200,fields=[String:String](),bytes=Data()
    if u==PublicUpdate.latest {
      precondition(request.httpMethod=="HEAD")
      switch scenario {
      case "network":client?.urlProtocol(self,didFailWithError:URLError(.notConnectedToInternet));return
      case "noRelease":code=404
      case "emptyRedirect":code=302;fields["Location"]="https://github.com/MAGE-64/Shrinkroom/releases"
      case "badRedirect":code=302;fields["Location"]="https://other.example/MAGE-64/Shrinkroom/releases/tag/v0.7.5"
      case "rateLimit":code=429
      default:code=302;fields["Location"]=PublicUpdate.base+"tag/v0.7.5"
      }
    }else if u==PublicUpdate.assetURL("v0.7.5","SHA256SUMS.txt") {
      precondition(request.httpMethod=="GET")
      switch scenario {
      case "missingManifest":code=404
      case "oversizeManifest":fields["Content-Length"]="16385"
      case "badSHA":bytes=Data(("xyz  "+name+"\n").utf8)
      default:bytes=Data((String(repeating:"a",count:64)+"  "+name+"\n").utf8)
      }
      if fields["Content-Length"]==nil {fields["Content-Length"]=String(bytes.count)}
    }else if u==PublicUpdate.assetURL("v0.7.5",name) {
      precondition(request.httpMethod=="HEAD")
      if scenario=="noDMG" {code=404}
      else {fields["Content-Length"]=scenario=="oversizeDMG" ? "1500000001":"12345"}
    }else{preconditionFailure("unexpected URL")}
    let r=HTTPURLResponse(url:u,statusCode:code,httpVersion:"HTTP/1.1",headerFields:fields)!
    client?.urlProtocol(self,didReceive:r,cacheStoragePolicy:.notAllowed)
    if !bytes.isEmpty{client?.urlProtocol(self,didLoad:bytes)}
    client?.urlProtocolDidFinishLoading(self)
  }
  override func stopLoading(){}
}
@main struct Fixtures {
  static func main() async {
    let d=UserDefaults.standard
    let cfg=PublicUpdate.configuration(asset:false);cfg.protocolClasses=[FakePublicProtocol.self]
    for (mode,expected) in [
      ("noRelease",UpdateOutcome.noPublishedRelease),("emptyRedirect",.noPublishedRelease),("missingManifest",.noPublishedRelease),("badSHA",.noPublishedRelease),("noDMG",.noPublishedRelease),("oversizeManifest",.noPublishedRelease),("oversizeDMG",.noPublishedRelease),("badRedirect",.failed),("rateLimit",.failed),("network",.failed),("available",.available("v0.7.5"))
    ] {
      d.set(mode,forKey:FakePublicProtocol.modeKey)
      let s=URLSession(configuration:cfg,delegate:PublicRedirectGuard(),delegateQueue:nil)
      let (out,_)=await PublicUpdate.check(s,current:ReleaseVersion("0.7.4")!,currentText:"0.7.4")
      print(mode,out);precondition(out==expected);s.finishTasksAndInvalidate()
    }
    d.removeObject(forKey:FakePublicProtocol.modeKey)
    print("PASS fixture transport: 11 outcomes, no API or Authorization")
  }
}
