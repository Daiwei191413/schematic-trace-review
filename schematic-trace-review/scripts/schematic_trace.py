"""Read-only schematic evidence. Python 3.10+. Run this file with --help."""
import argparse, csv, json, subprocess, sys
from collections import defaultdict, Counter
from pathlib import Path
from trace_reader import load, require, digest
from sheet_guard import compare_pages
from trace_rules import candidates

def save(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')

def table(path,header,rows):
    def cell(v):
        s=str(v)
        return "'"+s if s.lstrip().startswith(('=','-','+','@')) or s.startswith(('\t','\r','\n')) else s
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(header.split())
        for r in rows: w.writerow([cell(x) for x in r])

def validate(m,expected):
    names=[p['name'] for p in m['pages']]
    compare_pages(m.get('stored_pages',names),names)
    require(expected is None or expected==len(names),f'页数不符，要求 {expected} 页，读到 {len(names)} 页。请核对版本及页树。')
    require(not any(p['bus'] or p['hierarchy'] for p in m['pages']),'含总线入口或层次端口。需按完整路径和总线成员另审。')
    require(all(p['page'] in names for p in m['parts']) and all(p[0] in names for p in m['ports']+m['notes']),'记录所在页不存在')
    require(Counter(p['page'] for p in m['parts'])==Counter({p['name']:p['parts'] for p in m['pages']}),'页与器件计数不符')
    require(Counter(r[0] for r in m['ports'])==Counter({p['name']:p['ports'] for p in m['pages']}),'页与跨页端口计数不符')
    refs=defaultdict(list)
    for p in m['parts']:
        require(p['ref'].strip() and '?' not in p['ref'] and p['page'] in names,'位号未标注或器件所属页异常')
        refs[p['ref']].append(p)
    pins={}
    for p in m['pins']:
        ident=p['ref']+'.'+p['number']
        require(p['number'].strip() and ident not in pins,'物理脚重复或无编号，请按单元和实例路径另核 '+ident)
        require(p['nc'] in ('0','1') and p['page'] in [v['page'] for v in refs[p['ref']]],'引脚所属器件、页或 NC 字段异常')
        pins[ident]=p
    membership={}
    for k,net in m['nets'].items():
        require(k.strip() and isinstance(net['pins'],list),'扁平网络结构错误')
        for ident in net['pins']:
            require(ident in pins and ident not in membership,'未知或重复的扁平成员 '+ident)
            membership[ident]=k
    require(all(u[0] in m['nets'] for u in m['unresolved']),'无法定位未解析端口')
    return refs,pins,membership

def inspect(m,folder,expected):
    refs,pins,ids=validate(m,expected)
    nets=m['nets']
    folder.mkdir()
    save(folder/'snapshot.json',m)
    warnings=candidates(m['parts'])
    def flag(t,pg,who,why):
        warnings.append([t,pg,who,why])
    if not m.get('stored_pages'):flag('缺页树证据','','','仅有读回页名，请独立核对源图全部页面')
    for ref,ps in refs.items():
        if len(ps)>1:flag('同位号多图元',' / '.join(p['page'] for p in ps),ref,'按物理脚对齐，属性按字段集合比较，另查单元映射')
    issues=[]
    for k,v in m['unresolved']:
        issues.append(k)
        flag('缺失扁平成员','',k,'孤立标志 '+str(v)+'，禁止完整比对')
    by_name=defaultdict(set)
    by_ref=defaultdict(list)
    index={}
    for ident,p in sorted(pins.items()):
        k=ids.get(ident,'')
        net=nets.get(k,{})
        group=tuple(sorted(net.get('pins',[])))
        index[ident]=dict(**p,flat=net.get('name',''),group=group,id=k)
        by_ref[p['ref']].append(ident)
        local=p['local']
        if local and k:by_name[local].add(k)
        if bool(local)!=bool(k):
            flag('本地与扁平可见性不符',p['page'],ident,local+' | '+k)
            issues.append(ident)
        if p['nc']=='1' and (k or local):flag('标 NC 仍有网络',p['page'],ident,local+' | '+net.get('name',''))
        if p['nc']=='0' and not k and not local:flag('无网且无 NC',p['page'],ident,p['label'])
    for n,ks in by_name.items():
        if len(ks)>1:flag('同名分属不同网络','',n,' / '.join(sorted(ks)))
    for k,net in nets.items():
        group=sorted(net['pins'])
        if len(group)<2:flag('无编号脚网络' if not group else '单脚网络','',k,net['name']+' '+' '.join(group))
        aliases={pins[i]['local'] for i in group if pins[i]['local']}
        if len(aliases)>1:flag('同组多个本地名','',k,' / '.join(sorted(aliases)))
    ports=defaultdict(set)
    for page,name,local,xy in m['ports']:
        ports[name].add(page)
        if name!=local or not local:flag('端口名与局部网待核',page,name,local+' @ '+xy)
    for n,pages in ports.items():
        if len(pages)<2:flag('跨页名只出现在一页',next(iter(pages)),n,'检查全局电源、别名或孤立端口')
    def fields(data,filename,cols):
        table(folder/(filename+'.csv'),cols,([p.get(c,'') for c in cols.split()] for p in data))
    fields(m['pages'],'pages','name parts ports wires bus hierarchy')
    fields(m['parts'],'parts','page ref value footprint description code mpn dni symbol manufacturer assembly dnp')
    table(folder/'pins.csv','pin page label local flat_id flat nc xy members',
          ([i,p['page'],p['label'],p['local'],p['id'],p['flat'],p['nc'],p['xy'],' '.join(p['group'])] for i,p in index.items()))
    table(folder/'nets.csv','flat_id name count members',([k,v['name'],len(v['pins']),' '.join(sorted(v['pins']))] for k,v in nets.items()))
    table(folder/'ports.csv','page name local xy',m['ports'])
    table(folder/'notes.csv','page x y text',m['notes'])
    def side(i):
        return [i,index[i]['flat'],' '.join(v for v in index[i]['group'] if i!=v)]
    table(folder/'two_terminal.csv','ref value pin_A net_A adjacent_A pin_B net_B adjacent_B',
          ([r,refs[r][0]['value'],*side(z[0]),*side(z[1])] for r,z in by_ref.items() if len(z)==2 and len(refs[r])==1))
    table(folder/'findings.csv','类型 图页 对象 证据或动作',warnings)
    stats=dict(pages=len(m['pages']),page_names=sorted(p['name'] for p in m['pages']),parts=len(refs),symbols=len(m['parts']),
               pins=len(pins),flats=len(nets),active=sum(bool(n['pins']) for n in nets.values()),findings=len(warnings),
               incomplete=issues,reader=m.get('reader','snapshot'),sha256=m.get('source_sha256',''))
    return stats,index,refs

def compare(before,now,out):
    (sa,a,aa),(sb,b,bb)=before,now
    require(not (sa['incomplete'] or sb['incomplete']),'存在未解析成员，不能做完整版本比较。请单独导出两份证据。')
    counts=Counter(dict(membership=0,added=0,removed=0,renamed=0,nc=0,local=0))
    rows=[]
    for i in sorted(set(a)|set(b)):
        x,y=a.get(i,{}),b.get(i,{})
        flags=[]
        if not x or not y:flags.append('added' if y else 'removed')
        else:
            if x['group']!=y['group']: flags.append('membership')
            elif x['flat']!=y['flat']:flags.append('renamed')
            for k in ('local','nc','label','page'):
                if x[k]!=y[k]: flags.append(k)
        counts.update(flags)
        def desc(p):
            return [p.get(k,'') for k in ('page','label','local','flat','nc')]+[' '.join(p.get('group',[]))]
        if flags:rows.append([i,','.join(flags),*desc(x),*desc(y)])
    table(out/'pin_compare.csv','pin changes page_A label_A local_A flat_A nc_A members_A page_B label_B local_B flat_B nc_B members_B',rows)
    fields=Counter(dict(value=0,description=0,footprint=0,code=0))
    parts=[]
    for r in sorted(set(aa)|set(bb)):
        if r not in aa or r not in bb:
            fields['added' if r in bb else 'removed']+=1
            parts.append([r,'presence',int(r in aa),int(r in bb)])
            continue
        for k in 'page value description code footprint mpn dni symbol manufacturer assembly dnp'.split():
            x,y=[sorted(p.get(k,'') for p in d[r]) for d in (aa,bb)]
            if x!=y:
                fields[k]+=1
                parts.append([r,k,' | '.join(x),' | '.join(y)])
    table(out/'parts_compare.csv','ref field before after',parts)
    for file in ('ports','notes','pages'):
        def read(which):
            with (out/which/(file+'.csv')).open(encoding='utf-8-sig',newline='') as f:
                c=csv.reader(f)
                header=next(c)
                return header,Counter(tuple(r) for r in c)
        h,x=read('before')
        _,y=read('current')
        table(out/(file+'_compare.csv'),'side '+' '.join(h),([side,*r] for side,diff in [('A',x-y),('B',y-x)] for r in diff.elements()))
    return dict(pins=dict(counts),parts=dict(fields))

def pdf(path,out,expected):
    try: import pymupdf
    except ImportError: raise ValueError('PDF 辅助模式需另装 PyMuPDF。')
    sha=digest(path)
    words=[]
    info=[]
    with pymupdf.open(path) as doc:
        require(not doc.needs_pass and len(doc)>0,'PDF 加密或为空')
        require(expected is None or len(doc)==expected,'PDF 页数与预期不符')
        for i,page in enumerate(doc,1):
            tokens=page.get_text('words')
            words.extend([i,*w[:5]] for w in tokens)
            info.append([i,len(tokens),'少文字，需看原图' if len(tokens)<10 else '回原图复查连线'])
            page.get_pixmap(matrix=pymupdf.Matrix(1600/max(page.rect.width,page.rect.height),1600/max(page.rect.width,page.rect.height))).save(str(out/f'page_{i:03d}.png'))
    require(digest(path)==sha,'PDF 在读取期间有变化')
    table(out/'pdf_words.csv','page x0 y0 x1 y1 word',words)
    table(out/'pdf_pages.csv','page words review',info)
    return dict(pages=len(info),words=len(words),sha256=sha,mode='PDF')

def run(args,out):
    lines=['# 原理图审查证据','']
    if not args.demo and args.input.suffix.lower()=='.pdf':
        require(not args.before,'PDF 仅供单份辅助读图，不生成电气差异。')
        result=pdf(args.input,out,args.pages)
        lines.append(f"PDF 共 {result['pages']} 页。按坐标表定位文字，放大原图逐页核对连接点、跨页符号和位号。扫描页须人工读图，本次没有生成物理网络。")
    else:
        result={}
        inspected={}
        for side,path,expected in [('current',args.input,args.pages),('before',args.before,args.before_pages if args.before_pages is not None else args.pages)]:
            if args.demo:
                from trace_demo import example
                m=example(side=='current')
            elif path:
                m=load(path.resolve(strict=True),args)
            else:continue
            entry=inspect(m,out/side,expected)
            wanted=args.pins if side=='current' or args.before_pins is None else args.before_pins
            require(wanted is None or len(entry[1])==wanted,f'物理脚数不符，要求 {wanted}，读到 {len(entry[1])}。')
            inspected[side]=entry
            s=result[side]=entry[0]
            lines+=['## '+('当前图 B' if side=='current' else '基线图 A')+('（模拟数据）' if m.get('reader')=='synthetic' else ''),
                    f"{s['pages']} 页，{s['parts']} 个位号，{s['symbols']} 个图元，{s['pins']} 个物理脚，{s['flats']} 个扁平对象，其中 {s['active']} 个带脚。", 
                    f"有 {s['findings']} 条筛查线索。详见 {side}/findings.csv，数量不等于故障数。",'']
            if not m.get('stored_pages'):lines.append('缺少独立文件页目录，不能宣称页树核验通过。')
            if s['incomplete']:lines.append('**成员证据不足，禁止给出全图结论。**')
        if 'before' in inspected:
            delta=result['difference']=compare(inspected['before'],inspected['current'],out)
            p,v=delta['pins'],delta['parts']
            lines+=['## 从 A 到 B',f"共同引脚中，{p['membership']} 个同网成员集合变化，{p['renamed']} 个同组改网名，{p['nc']} 个 NC 标记变化。新增 {p['added']} 脚，移除 {p['removed']} 脚。",
                    f"位号属性变化包括标称 {v['value']}、描述 {v['description']}、封装 {v['footprint']}、编码 {v['code']}。各类可重叠。",'']
        lines+=['从 pins.csv 按位号.脚号定位同网成员。two_terminal.csv 展开两端邻接，结合装配、方向及供电时序核实驱动。图元重复或改号需另核映射。']
    lines+=['','本次未执行原生 ERC、板级或实物验证。请逐条核对证据和适用工况。']
    save(out/'summary.json',result)
    (out/'review.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',nargs='?',type=Path,help='当前 DSN / snapshot.json / PDF')
    parser.add_argument('--demo',action='store_true')
    parser.add_argument('--before',type=Path)
    parser.add_argument('--out',type=Path,required=True,help='新建输出目录')
    parser.add_argument('--pages',type=int)
    parser.add_argument('--before-pages',type=int)
    parser.add_argument('--pins',type=int)
    parser.add_argument('--before-pins',type=int)
    parser.add_argument('--cadence')
    parser.add_argument('--temp',type=Path)
    parser.add_argument('--zh-cn',action='store_true',help='强制中文模式。非 ASCII 页名默认自动启用。')
    a=parser.parse_args()
    if bool(a.input)==a.demo or (a.demo and a.before):parser.error('指定一份当前图或 --demo。')
    if (a.before_pages is not None or a.before_pins is not None) and not (a.before or a.demo):parser.error('基线参数需 --before 或 --demo')
    try:
        if a.temp:a.temp=a.temp.resolve(strict=True)
        out=a.out.resolve()
        require(not out.exists(),'输出目录已存在，请指定新目录。')
        import tempfile
        out.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=a.temp,prefix='trace_') as d:
            result=run(a,Path(d))
            import shutil
            shutil.copytree(d,out)
        print(out/'review.md')
        return 2 if result.get('current',{}).get('incomplete') else 0
    except (ValueError,KeyError,TypeError,OSError,RuntimeError,IndexError,subprocess.SubprocessError) as exc:
        print('审查未完整完成，不能据此放行。',exc,file=sys.stderr)
        return 2
if __name__=='__main__':sys.exit(main())

