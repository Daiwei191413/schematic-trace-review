"""Cross-check Capture against the saved compound-file directory, not a second DBO iterator."""
from collections import Counter
from pathlib import Path
import os, shutil, struct, subprocess

HERE = Path(__file__).resolve().parent
END, FREE = 0xfffffffe, 0xffffffff

def require(ok, text):
    if not ok:
        raise ValueError(text)

def stored_pages(path):
    """Read live directory children only. Never infer sheet names by scanning raw strings."""
    with Path(path).open('rb') as f:
        h=f.read(512)
        require(len(h)==512 and h[:8]==bytes.fromhex('d0cf11e0a1b11ae1') and h[28:30]==b'\xfe\xff','不是支持的复合文档')
        u=lambda b,i:struct.unpack_from('<I',b,i)[0]
        size=1<<struct.unpack_from('<H',h,30)[0]
        require(size in (512,4096),'不支持此扇区大小')
        limit=f.seek(0,2)//size-1
        def sector(n):
            require(n<limit,'目录扇区越界')
            f.seek((n+1)*size)
            data=f.read(size)
            require(len(data)==size,'扇区截断')
            return data
        def words(b):
            return struct.unpack('<%dI'%(size//4),b)
        ids=list(struct.unpack_from('<109I',h,76))
        nxt=u(h,68)
        seen=set()
        for _ in range(u(h,72)):
            require(nxt not in seen,'扩展分配表循环')
            seen.add(nxt)
            block=words(sector(nxt))
            ids.extend(block[:-1])
            nxt=block[-1]
        nfat=u(h,44)
        require(0<nfat<=min(len(ids),limit) and len(set(ids[:nfat]))==nfat,'文件分配表异常')
        cache={}
        def next_sector(n):
            k,m=divmod(n,size//4)
            require(k<nfat,'目录链越界')
            if k not in cache:cache[k]=words(sector(ids[k]))
            return cache[k][m]
        n=u(h,48)
        chain=set()
        directory=[]
        while n!=END:
            require(n not in chain,'目录循环')
            chain.add(n)
            block=sector(n)
            directory.extend(block[i:i+128] for i in range(0,size,128))
            n=next_sector(n)
    require(directory and directory[0][66]==5,'根目录缺失')
    def children(parent):
        todo=[u(parent,76)]
        found=set()
        while todo:
            k=todo.pop()
            if k==FREE: continue
            require(k<len(directory) and k not in found,'目录树异常')
            found.add(k)
            e=directory[k]
            length=struct.unpack_from('<H',e,64)[0]
            require(e[66] in (1,2) and 2<length<=64 and not length%2,'无效目录项')
            todo.extend([u(e,68),u(e,72)])
            yield e[:length-2].decode('utf-16le'),e
    roots={}
    views=[e for key,e in children(directory[0]) if key.casefold()=='views' and e[66]==1]
    require(len(views)==1,'原理图视图目录不唯一')
    for name,entry in children(views[0]):
        if entry[66]!=1: continue
        for key,item in children(entry):
            if key.casefold()=='pages' and item[66]==1:
                sheets=[s for s,node in children(item) if node[66]==2]
                require(sheets and name not in roots,'页目录为空或重复')
                roots[name]=sorted(sheets)
    require(len(roots)==1,'未找到唯一的原理图页目录。层次图或未知格式请另核完整页树。')
    return next(iter(roots.values()))

def compare_pages(expected,actual):
    good=lambda a:bool(a) and len(set(a))==len(a) and all(x.strip() for x in a)
    require(good(expected) and good(actual) and Counter(expected)==Counter(actual),
            f'页目录不一致，文件内 {expected!r}，原生读回 {actual!r}。停止全图结论，检查页名、区域设置或 --zh-cn。')

def page_rows(text):
    return [s.split('\t')[1] for s in text.splitlines() if s.startswith('PAGE\t')]

def native_command(tcl,script,argv,cwd,env,zh):
    """Build arguments for an isolated native child. Never change the system locale."""
    exe=Path(tcl).resolve(strict=True)
    cwd=Path(cwd).resolve(strict=True)
    if not zh: return [exe,script,*argv]
    runt=exe.parent/'tcl84.dll'
    csc=Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    require(csc.is_file() and runt.is_file(),'中文页兼容读取需.NET Framework 4.x的32位csc及Capture 16.6配套Tcl84。')
    code=(HERE/'ChinesePages.cs').read_text(encoding='utf8').replace('__TCL84__',str(runt).replace('"','""'))
    target=cwd/'review_host.exe'
    if not target.is_file():
        (cwd/'review_host.cs').write_text(code,encoding='utf-8-sig')
        proc=subprocess.run([csc,'/nologo','/target:exe','/platform:x86','/out:review_host.exe','review_host.cs'],
                            cwd=cwd,env=env,capture_output=True,timeout=60,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        require(proc.returncode==0,'中文兼容助手编译失败。检查本机.NET Framework。')
    def literal(v):
        return '[encoding convertfrom utf-8 [binary format H* {'+str(v).encode().hex()+'}]]'
    shutil.copyfile(script,cwd/'read_only.tcl')
    setup='set argv [list '+' '.join(literal(v) for v in argv)+']\nset argc [llength $argv]\nsource read_only.tcl\n'
    (cwd/'launch.tcl').write_text(setup,encoding='ascii')
    return [target,exe]

