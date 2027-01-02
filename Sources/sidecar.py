"""OSV + LRF are one logical item. Only the candidate gets a new sidecar."""
import os,unicodedata
from pathlib import Path
from vault import require,regular,stamp,local,syncdir,copy_candidate

def key(s):
    return unicodedata.normalize('NFC',s).casefold()

def locate(movie):
    require(movie.suffix.lower()=='.osv','OSV required')
    paths=[p for p in movie.parent.iterdir()
           if p.suffix.lower()=='.lrf' and key(p.stem)==key(movie.stem)]
    require(len(paths)<=1,'存在同名 LRF 冲突 / Ambiguous LRF companions')
    if not paths:return None
    p=paths[0]
    require(p.stem==movie.stem,'LRF 大小写或文件名冲突 / LRF stem differs')
    regular(local(p))
    return p

def snapshot(movie):
    p=locate(movie)
    return dict(path=str(p),stamp=stamp(p)) if p else None

def export(src,dst,before):
    require(src.name==dst.name and src.parent!=dst.parent,'OSV 名称或目录错误 / OSV name or folder mismatch')
    require(snapshot(src)==before,'源 LRF 已变化 / Source LRF changed')
    require(locate(dst) is None,'目标 LRF 已存在，不覆盖 / Existing LRF, no overwrite')
    if not before:return dict(source=None,candidate=None)
    old=Path(before['path'])
    new=dst.parent/old.name
    copy_candidate(old,new)
    candidate=snapshot(dst)
    require(candidate and candidate['stamp'][2]==before['stamp'][2] and
            candidate['stamp'][-1]==before['stamp'][-1] and
            candidate['stamp'][:2]!=before['stamp'][:2] and snapshot(src)==before,
            'LRF 完整性核验失败 / LRF integrity check failed')
    return dict(source=before,candidate=candidate)


def locate_xml(movie):
    if movie.suffix.lower() not in ('.mov','.mp4','.mxf','.crm','.rmf','.r3d','.braw','.ari','.arx','.nev','.vrw','.cine','.cri'): return []
    # Sony clip metadata convention: C0001M01.XML; also exact stem XML.
    # Never sweep a directory or guess project/global metadata.
    stems={key(movie.stem),key(movie.stem+'M01')}
    matches=[p for p in movie.parent.iterdir() if p.suffix.lower()=='.xml' and key(p.stem) in stems]
    require(len({key(p.name) for p in matches})==len(matches),'同名 XML 冲突 / Ambiguous XML companions')
    for p in matches:regular(local(p))
    return sorted(matches,key=lambda x:key(x.name))

def xml_snapshot(movie):
    return [dict(path=str(p),stamp=stamp(p)) for p in locate_xml(movie)]

def export_xml(src,dst,before):
    require(src.stem==dst.stem and src.parent!=dst.parent,'XML 名称或目录错误 / XML companion mismatch')
    require(xml_snapshot(src)==before,'源 XML 已变化 / Original XML conflict')
    require(not locate_xml(dst),'目标 XML 已存在，不覆盖 / Existing XML, no overwrite')
    for record in before:copy_candidate(Path(record['path']),dst.parent/Path(record['path']).name)
    candidate=xml_snapshot(dst)
    require(len(candidate)==len(before),'XML 数量不一致 / XML count mismatch')
    for a,b in zip(before,candidate):
        require(Path(a['path']).name==Path(b['path']).name and a['stamp'][2:3]==b['stamp'][2:3] and a['stamp'][-1]==b['stamp'][-1] and a['stamp'][:2]!=b['stamp'][:2],
                'XML 完整性核验失败 / XML integrity check failed')
    require(xml_snapshot(src)==before,'源 XML 已变化 / Original XML conflict')
    return dict(source=before,candidate=candidate)

def check_xml(j,action,src,dst):
    pair=j['verified'].get('xml')
    current=xml_snapshot(src)
    if pair is None:
        # Legacy journals have no XML proof; never newly seal/purge if a companion exists.
        require(not current or action=='restore','旧成品没有 XML 校验记录 / Missing XML proof')
        return
    require(current==pair['source'],'源 XML 缺失或变更 / Original XML conflict')
    if action!='restore':require(xml_snapshot(dst)==pair['candidate'],'候选 XML 缺失或变更 / Candidate XML conflict')
    require(len(pair['source'])==len(pair['candidate']),'XML 状态冲突 / XML state mismatch')
    for a,b in zip(pair['source'],pair['candidate']):require(a['stamp'][-1]==b['stamp'][-1],'XML SHA-256 mismatch')

# Canon Custom Picture profiles are opaque companions, not video or proxy files.
CPF_PRIMARY={'.mp4','.mov','.crm','.mxf'}
def locate_cpf(movie):
    if movie.suffix.lower() not in CPF_PRIMARY:return []
    matches=[p for p in movie.parent.iterdir() if p.suffix.lower()=='.cpf' and key(p.stem)==key(movie.stem)]
    require(len(matches)<=1,'HOLD · 同名 CPF 冲突 / Ambiguous CPF companions')
    if not matches:return []
    p=matches[0]
    require(p.stem==movie.stem,'HOLD · CPF 文件名大小写或规范化冲突 / CPF exact stem mismatch')
    # A live primary plus another case-equivalent primary is ambiguous. A
    # missing RAW after a verified same-stem MOV installation is checked via
    # the journal independently, not considered a second live primary.
    siblings=[x for x in movie.parent.iterdir() if x.suffix.lower() in CPF_PRIMARY and key(x.stem)==key(movie.stem)]
    require(len(siblings)<=1 and (not movie.exists() or siblings==[movie]),'HOLD · CPF 对应多个主片 / Ambiguous CPF primary')
    regular(local(p))
    return [p]

def cpf_snapshot(movie):
    return [dict(path=str(p),stamp=stamp(p)) for p in locate_cpf(movie)]

def export_cpf(src,dst,before):
    require(src.stem==dst.stem and src.parent!=dst.parent,'CPF 名称或目录错误 / CPF companion mismatch')
    require(cpf_snapshot(src)==before,'HOLD · 源 CPF 已变化 / Original CPF conflict')
    require(not locate_cpf(dst),'HOLD · 目标 CPF 已存在，不覆盖 / Existing CPF, no overwrite')
    for record in before:copy_candidate(Path(record['path']),dst.parent/Path(record['path']).name)
    candidate=cpf_snapshot(dst)
    require(len(candidate)==len(before),'CPF 数量不一致 / CPF count mismatch')
    for a,b in zip(before,candidate):
        require(Path(a['path']).name==Path(b['path']).name and a['stamp'][2]==b['stamp'][2] and a['stamp'][-1]==b['stamp'][-1] and a['stamp'][:2]!=b['stamp'][:2],
                'CPF 完整性核验失败 / CPF integrity check failed')
    require(cpf_snapshot(src)==before,'HOLD · 源 CPF 已变化 / Original CPF conflict')
    return dict(source=before,candidate=candidate)

def check_cpf(j,action,src,dst):
    pair=j['verified'].get('cpf')
    current=cpf_snapshot(src)
    if pair is None:
        require(not current or action=='restore','HOLD · 旧成品没有 CPF 校验记录 / Missing CPF proof')
        return
    require(current==pair['source'],'HOLD · 源 CPF 缺失或变更 / Original CPF conflict')
    if action!='restore':require(cpf_snapshot(dst)==pair['candidate'],'HOLD · 候选 CPF 缺失或变更 / Candidate CPF conflict')
    require(len(pair['source'])==len(pair['candidate']),'CPF state mismatch')
    for a,b in zip(pair['source'],pair['candidate']):
        require(a['stamp'][-1]==b['stamp'][-1] and a['stamp'][2]==b['stamp'][2],'CPF SHA-256 mismatch')

def check(j,action):
    src,dst=map(Path,(j['source'],j['candidate']))
    require(src.suffix.lower() not in ('.lrf','.xml','.cpf') and dst.suffix.lower() not in ('.lrf','.xml','.cpf'),'附属文件不能单独操作 / Sidecar is protected')
    if src.suffix.lower()!='.osv':
        check_xml(j,action,src,dst)
        check_cpf(j,action,src,dst)
        return
    pair=j['verified'].get('lrf')
    require(isinstance(pair,dict) and src.name==dst.name,'缺少配对记录 / Missing OSV companion record')
    require(snapshot(src)==pair['source'],'源 LRF 缺失或变更 / Original LRF conflict')
    if action!='restore':
        require(snapshot(dst)==pair['candidate'],'候选 LRF 缺失或变更 / Candidate LRF conflict')
    require((pair['source'] is None)==(pair['candidate'] is None),'LRF 状态冲突 / LRF state mismatch')
    if pair['source']:
        require(pair['source']['stamp'][-1]==pair['candidate']['stamp'][-1],'LRF SHA-256 mismatch')
