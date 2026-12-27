"""Conservative consistency checks. No part substitutions or hardware verdicts."""
from collections import defaultdict
from decimal import Decimal
import re

CAP=re.compile(r'(?<![\d.])(\d+(?:\.\d+)?)\s*([pPnNuUµμm]?)[Ff](?![A-Za-z])')
OHM=re.compile(r'(?<![\w.])(\d+(?:\.\d+)?)\s*([kKMm]?)(?:Ω|[Oo][Hh][Mm][Ss]?|[Rr])(?![A-Za-z])')
SCALE={'p':-12,'P':-12,'n':-9,'N':-9,'µ':-6,'μ':-6,'u':-6,'U':-6,'m':-3,'':0,'k':3,'K':3,'M':6}
def quantity(match):
    return Decimal(match[1]).scaleb(SCALE[match[2]])
def candidates(parts):
    by_code=defaultdict(list)
    flags=[]
    for p in parts:
        r=p['ref']
        value=p['value'].strip()
        desc=p.get('description','').strip()
        code=p.get('code','').strip()
        key=value.casefold()
        def add(label):
            flags.append([label,p.get('page',''),r,value+' | '+desc])
        if re.fullmatch(r'C\d+[A-Za-z]*',r,re.I) and (v:=CAP.fullmatch(value)):
            key=('F',quantity(v))
            q=CAP.search(desc)
            if q and quantity(q)!=key[1]: add('电容标称与描述不符')
        elif re.fullmatch(r'R\d+[A-Za-z]*',r,re.I):
            v=OHM.fullmatch(value) or re.fullmatch(r'(\d+(?:\.\d+)?)\s*([kKMm]?)',value)
            if v:
                key=('Ohm',quantity(v))
                q=OHM.search(desc)
                if q and quantity(q)!=key[1]: add('电阻标称与描述不符')
        elif r.upper().startswith('U') and re.search(r'LDO|VREG|REGULATOR|稳压',desc,re.I):
            v=re.search(r'-(\d+\.\d+)(?:/|$)',value)
            q=re.search(r'(?<![\d.])(\d+(?:\.\d+)?)\s*[Vv](?![a-zA-Z])',desc)
            if v and q and Decimal(v[1])!=Decimal(q[1]):add('型号后缀与描述电压待核')
        elif r.upper().startswith('Q') and all(re.fullmatch(r'(?=.*\d)[A-Za-z][A-Za-z0-9-]{3,}',s) for s in (desc,value)):
            if desc.casefold()!=value.casefold():add('分立器件型号与描述待核')
        if code and code.upper() not in ('-','N/A','TBD','NC','DNP','NONE') and value:
            by_code[code].append((key,r,value))
    for code,items in by_code.items():
        if len({k for k,r,v in items})>1:
            flags.append(['同物料编码有多个标称','',code,' / '.join(r+'='+v for k,r,v in items)])
    return flags

