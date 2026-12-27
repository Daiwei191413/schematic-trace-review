"""Synthetic flat example. No real parts, signals or customer records."""
def example(after):
    key='ENABLE' if after else 'GATE'
    parts=[]
    pins=[]
    def add(page,r,v,d,rows):
        parts.append(dict(page=page,ref=r,value=v,description=d,footprint='DEMO',code='',mpn='',dni='',symbol='',manufacturer=''))
        for number,label,local in rows:
            pins.append(dict(page=page,ref=r,number=number,label=label,local=local,nc='0',xy=''))
    add('控制','U21','CTRL','',[('7','OUT','ENABLE')])
    add('控制','R37','10K','10kΩ',[('1','1','ENABLE'),('2','2','GND')])
    add('负载','U42','LOAD','',[('2','EN',key)])
    add('负载','C55','1nF','1000pF' if after else '100nF',[('1','1',key),('2','2','GND')])
    nets={}
    for i,n in enumerate(dict.fromkeys(p['local'] for p in pins)):
        nets[str(i+(70 if after else 1))]=dict(name=n,pins=[p['ref']+'.'+p['number'] for p in pins if p['local']==n])
    sheets=['框图','控制','负载']
    pages=[dict(name=x,parts=sum(p['page']==x for p in parts),ports=int(x!='框图'),wires=0,bus=0,hierarchy=0) for x in sheets]
    return dict(schema=1,root='EXAMPLE',source='demo-B' if after else 'demo-A',reader='synthetic',pages=pages,stored_pages=sheets,
                pins=pins,nets=nets,parts=parts,ports=[['控制','ENABLE','ENABLE',''],['负载',key,key,'']],notes=[],unresolved=[])

