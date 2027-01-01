import Foundation
@main struct VerifyUpdate {
  static func main() throws {
    let a=ReleaseVersion("0.7.4")!, b=ReleaseVersion("v0.7.10")!
    precondition(a < b)
    precondition(ReleaseVersion("v0.7.4-rc.1")! < a)
    precondition(ReleaseVersion("0.7.4-rc.2")! < ReleaseVersion("0.7.4-rc.10")!)
    precondition(ReleaseVersion("not-version")==nil && ReleaseVersion("0.7")==nil && ReleaseVersion("")==nil && ReleaseVersion("01.7.4")==nil)
    let json="""
    [
      {"tag_name":"v0.7.10","html_url":"https://github.com/MAGE-64/Shrinkroom/releases/tag/v0.7.10","draft":false,"prerelease":false,"assets":[{"id":123,"name":"Shrinkroom-0.7.10-macOS-arm64.zip","size":1234,"state":"uploaded","digest":"sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},{"id":456,"name":"Shrinkroom-0.7.10-macOS-arm64.dmg","size":4321,"state":"uploaded","digest":"sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}]},
      {"tag_name":"v0.8.0-rc.1","html_url":"https://github.com/MAGE-64/Shrinkroom/releases/tag/v0.8.0-rc.1","draft":false,"prerelease":true,"assets":[]},
      {"tag_name":"v1.0.0","html_url":"https://github.com/MAGE-64/Shrinkroom/releases/tag/v1.0.0","draft":true,"prerelease":false,"assets":[]}
    ]
    """
    let releases=try JSONDecoder().decode([GitHubUpdateRelease].self,from:Data(json.utf8))
    let stable=UpdateSelection.newest(releases,current:a,includePreview:false)
    precondition(stable.0 == .available("v0.7.10") && stable.1?.asset?.id == 456)
    precondition(UpdateSelection.newest(releases,current:a,includePreview:true).0 == .available("v0.7.10"))
    precondition(UpdateSelection.newest(Array(releases.dropFirst()),current:a,includePreview:true).0 == .noPublishedRelease)
    let data=Data(json.utf8)
    precondition(UpdateSelection.response(data:data,httpStatus:200,networkError:false,current:a,includePreview:false).0 == .available("v0.7.10"))
    precondition(UpdateSelection.response(data:data,httpStatus:200,networkError:false,current:b,includePreview:false).0 == .current)
    precondition(UpdateSelection.response(data:Data("[]".utf8),httpStatus:200,networkError:false,current:a,includePreview:false).0 == .noPublishedRelease)
    precondition(UpdateSelection.response(data:nil,httpStatus:nil,networkError:true,current:a,includePreview:false).0 == .failed)
    precondition(UpdateSelection.response(data:Data("invalid".utf8),httpStatus:200,networkError:false,current:a,includePreview:false).0 == .failed)
    let zipOnly=GitHubUpdateRelease(tag_name:"v0.7.11",html_url:"https://github.com/MAGE-64/Shrinkroom/releases/tag/v0.7.11",body:nil,draft:false,prerelease:false,assets:[GitHubUpdateAsset(id:9,name:"Shrinkroom-0.7.11-macOS-arm64.zip",size:42,state:"uploaded",digest:"sha256:"+String(repeating:"a",count:64))])
    precondition(UpdateSelection.newest([zipOnly]+releases,current:a,includePreview:false).0 == .available("v0.7.10"))
    precondition(UpdateSelection.newest([zipOnly],current:a,includePreview:false).0 == .noPublishedRelease)
    precondition(UpdateSelection.newest(releases,current:b,includePreview:false).0 == .current)
    precondition(UpdateSelection.newest([],current:a,includePreview:false).0 == .noPublishedRelease)
    precondition(UpdateSelection.status(404) == .privateOrMissing && UpdateSelection.status(401) == .unauthorized && UpdateSelection.status(403) == .rateLimited && UpdateSelection.status(500) == .failed)
    let missing=GitHubUpdateAsset(id:1,name:"Shrinkroom-0.7.10-macOS-arm64.zip",size:42,state:"uploaded",digest:nil)
    let other=GitHubUpdateAsset(id:2,name:"Other-0.7.10-macOS-arm64.zip",size:42,state:"uploaded",digest:"sha256:"+String(repeating:"a",count:64))
    precondition(!missing.qualified && !other.qualified)
    precondition(UpdateService.repo == "MAGE-64/Shrinkroom")
    print("PASS canonical repository and DMG only; source/ZIP-only skipped; network failure; semantic tags, preview filters, draft rejection, 404/private vs empty vs current, asset name + digest gate")
  }
}
