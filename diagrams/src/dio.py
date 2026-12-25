import html
PAL={'svc':('#dae8fc','#6c8ebf'),'store':('#e1d5e7','#9673a6'),'ai':('#f8cecc','#b85450'),
     'cfg':('#fff2cc','#d6b656'),'ops':('#d5e8d4','#82b366'),'actor':('#f5f5f5','#666666'),
     'ext':('#fdf0ec','#b85450'),'new':('#ffe6cc','#d79b00')}
class D:
    def __init__(s,name,did,w,h):
        s.name,s.did,s.w,s.h=name,did,w,h; s.cells=[]; s.n=0
    def _id(s,p='c'): s.n+=1; return f'{p}{s.n}'
    def text(s,x,y,w,h,t,size=12,bold=False,color='#111',align='left'):
        i=s._id('t'); st=f"text;html=1;fillColor=none;strokeColor=none;fontSize={size};fontStyle={1 if bold else 0};fontColor={color};align={align};verticalAlign=top;whiteSpace=wrap;"
        s.cells.append(f'<mxCell id="{i}" value="{html.escape(t)}" style="{st}" vertex="1" parent="1"><mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'); return i
    def zone(s,x,y,w,h,label,color='#6c8ebf',fill='#f7f9fc',dashed=True,lc=None):
        i=s._id('z'); st=f"rounded=1;arcSize=2;fillColor={fill};strokeColor={color};dashed={1 if dashed else 0};strokeWidth=2;html=1;align=left;verticalAlign=top;spacingLeft=12;spacingTop=6;fontSize=13;fontStyle=1;fontColor={lc or color};whiteSpace=wrap;"
        s.cells.append(f'<mxCell id="{i}" value="{html.escape(label)}" style="{st}" vertex="1" parent="1"><mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'); return i
    def box(s,x,y,w,h,title,detail='',kind='svc',deferred=False,step=None):
        f,c=PAL[kind]; i=s._id('b')
        lab=f'<b>{html.escape(title)}</b>'
        if step: lab=f'<font style="font-size:10px;color:#fff;background-color:#333">&nbsp;{step}&nbsp;</font> '+lab
        if detail: lab+='<br><font style="font-size:10px">'+'<br>'.join(html.escape(l) for l in detail.split('\n'))+'</font>'
        st=f"rounded=1;whiteSpace=wrap;html=1;fillColor={f};strokeColor={c};fontSize=12;fontColor=#222;arcSize=8;"
        if deferred: st+="dashed=1;strokeWidth=3;strokeColor=#d6b656;fillColor=#fffbe6;"
        s.cells.append(f'<mxCell id="{i}" value="{html.escape(lab)}" style="{st}" vertex="1" parent="1"><mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'); return i
    def edge(s,a,b,label='',kind='n',exit=None,entry=None,pts=None):
        i=s._id('e'); col={'n':'#333333','fail':'#cc0000','batch':'#2e7d32','async':'#d79b00','cfg':'#b8860b'}[kind]
        st=f"edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=1;strokeColor={col};fontSize=10;fontColor=#1f3b70;labelBackgroundColor=#ffffff;strokeWidth=1.5;"
        if kind in('fail','async','cfg'): st+="dashed=1;"
        if exit: st+=f"exitX={exit[0]};exitY={exit[1]};exitDx=0;exitDy=0;"
        if entry: st+=f"entryX={entry[0]};entryY={entry[1]};entryDx=0;entryDy=0;"
        g='<mxGeometry relative="1" as="geometry">'
        if pts: g+='<Array as="points">'+''.join(f'<mxPoint x="{px}" y="{py}"/>' for px,py in pts)+'</Array>'
        g+='</mxGeometry>'
        s.cells.append(f'<mxCell id="{i}" value="{html.escape(label)}" style="{st}" edge="1" parent="1" source="{a}" target="{b}">{g}</mxCell>'); return i
    def xml(s):
        return (f'<mxfile host="app.diagrams.net"><diagram name="{html.escape(s.name)}" id="{s.did}"><mxGraphModel dx="1600" dy="900" grid="1" gridSize="10" guides="1" page="1" pageWidth="{s.w}" pageHeight="{s.h}"><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
                + ''.join(s.cells) + '</root></mxGraphModel></diagram></mxfile>')
    def save(s,path): open(path,'w').write(s.xml())
