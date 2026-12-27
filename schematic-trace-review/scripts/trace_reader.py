"""Native acquisition. Copy only the selected design. Never save a design."""
import hashlib, json, os, shutil, subprocess, tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import unquote
from sheet_guard import stored_pages, compare_pages, native_command

HERE = Path(__file__).resolve().parent
def require(test, message):
    if not test:
        raise ValueError(message)

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def command(cmd, cwd, env):
    result = subprocess.run(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                            timeout=120, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode or result.stderr.strip():
        raise ValueError('原生读取或编译异常 '+str(result.returncode)+' '+(result.stderr or result.stdout)[-550:].decode('utf8','replace'))
    return result.stdout.decode('utf8')

def capture(path, args):
    require(os.name=='nt', '直接读取DSN需要Windows及本机Capture 16.6。可改用已导出的快照。')
    home = args.cadence or os.environ.get('CDSROOT')
    require(home and Path(home).is_absolute(), '指定可信的Capture 16.6安装根目录 --cadence，或设置CDSROOT。')
    tools = Path(home).resolve()/'tools'
    base = tools/'tcltk/8.4/bin'
    exe = base/'tclsh.exe'
    dll = tools/'capture/orDb_Dll_Tcl.dll'
    require(exe.is_file() and dll.is_file(), '未找到16.6的Tcl或DBO运行组件。')
    with path.open('rb') as f:
        require(f.read(8)==bytes.fromhex('d0cf11e0a1b11ae1'),'未识别为Capture复合文档。检查文件格式。')
    with tempfile.TemporaryDirectory(dir=args.temp,prefix='sch_') as d:
        folder=Path(d).resolve()
        require(str(folder).isascii(), '为旧版Capture提供本机纯英文临时根目录 --temp。')
        original=digest(path)
        target=folder/'sheet.dsn'
        shutil.copyfile(path,target)
        require(digest(target)==original,'副本校验失败')
        pages=stored_pages(target)
        env=dict(os.environ,TEMP=d,TMP=d,TMPDIR=d)
        env['PATH']=os.pathsep.join(map(str,[tools/'capture',tools/'bin',base,env['PATH']]))
        zh=args.zh_cn or any(not p.isascii() for p in pages)
        mode='x86-zh-CN' if zh else 'tclsh'
        cmd=native_command(exe,HERE/'capture.tcl',[target.as_posix(),dll.as_posix()],folder,env,zh)
        try:
            result=command(cmd,folder,env)
        finally:
            require(digest(path)==original and digest(target)==original, '原件或读取副本校验值发生变化，停止使用本次结果。')
        model=parse(result)
        compare_pages(pages,[p["name"] for p in model["pages"]])
        model.update(stored_pages=pages,reader=mode,source_sha256=original,source=path.name)
        return model

def parse(text):
    result=dict(schema=1,pages=[],parts=[],pins=[],nets={},ports=[],notes=[],unresolved=[])
    pg=None
    names=[]
    done=False
    parts=pins=ports=0
    widths=dict(ROOT=3,NAME=1,PAGE=6,PART=12,PIN=7,PORT=4,NOTE=4,CLOSE=1,NET=2,MEMBER=3,UNRESOLVED=2,END=3)
    for i,line in enumerate(text.split('\n')):
        if not line: continue
        tag,*r=[unquote(v,errors='strict') for v in line.rstrip('\r').split('\t')]
        require(not done and tag in widths and widths[tag]==len(r),'记录格式异常，行 '+str(i+1))
        if tag=='ROOT':
            require(i==0 and int(r[1])==1,'只接受单层根原理图。层次图请按完整实例路径导出并另审。')
            result['root']=r[0]; total=int(r[2])
        elif tag=='NAME': names.append(r[0])
        elif tag=='PAGE':
            require(pg is None and not result['nets'],'缺页尾或页序异常')
            pg=r[0]; expected=(int(r[1]),int(r[2])); parts=ports=0; current=None
            result['pages'].append(dict(name=pg,parts=expected[0],ports=expected[1],wires=int(r[3]),bus=int(r[4]),hierarchy=int(r[5])))
        elif tag in ('CLOSE','PIN','PART','PORT','NOTE'):
            require(pg and pg==r[0],'页码记录不一致')
            if tag=='PART':
                current=r[1];parts+=1
                result['parts'].append(dict(zip('page ref value footprint description code mpn dni symbol manufacturer assembly dnp'.split(),r)))
            elif tag=='PIN':
                require(r[1]==current and r[5] in ('0','1'),'引脚记录与器件不符')
                pins+=1
                result['pins'].append(dict(zip('page ref number label local nc xy'.split(),r)))
            elif tag=='PORT':
                ports+=1;result['ports'].append(r)
            elif tag=='NOTE':
                result['notes'].append(r)
            else:
                require(expected==(parts,ports),'器件或跨页端口数量不符')
                pg=None
        elif tag=='NET':
            require(pg is None and r[0] not in result['nets'],'网络记录异常')
            result['nets'][r[0]]=dict(name=r[1],pins=[])
        elif tag=='MEMBER':
            result['nets'][r[0]]['pins'].append(r[1]+'.'+r[2])
        elif tag=='UNRESOLVED': result['unresolved'].append(r)
        elif tag=='END':
            require('root' in result and not pg and list(map(int,r))==[len(result['pages']),pins,len(result['nets'])] and total==len(names)==len(result['pages']),'页、脚或网络计数尾标不符')
            done=True
    require(done and Counter(names)==Counter(x['name'] for x in result['pages']), '采集不完整或页目录异常。核对页树并尝试 --zh-cn。')
    return result

def load(path,args):
    kind=path.suffix.lower()
    require(kind in ('.json','.dsn'),'输入应为DSN、此工具的JSON快照或单份PDF。')
    model=capture(path,args) if kind=='.dsn' else json.loads(path.read_text(encoding='utf-8-sig'))
    require(model['schema']==1 and model['pages'] and model['pins'],'不支持的快照结构或缺少实体引脚')
    return model

