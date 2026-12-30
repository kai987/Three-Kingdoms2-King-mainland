"""Names attested in regional gazetteers. A record is not an excavated coordinate."""
from pathlib import Path
import re,hashlib,subprocess
# Wikisource snapshot revisions. Variant forms are the lookup keys in that
# edition. Keep later attestations separate from Eastern Han references.
volumes={
'109':(14157965,'henan=雒阳 henei=怀 hongnong=弘农 jingzhao=长安 fengyi=临晋 fufeng=槐里'),
'110':(14157984,'wei=鄴 zhongshan=盧奴 anping=信都'),
'111':(14157989,'chenliu=陳留 dongjun=濮陽 jiyin=定陶 dongping=無鹽 donghai=郯 xiapi=下邳'),
'112':(14157993,'qi=臨淄 pingyuan=平原 jinan=東平陵 nanyang=宛 nanjun=江陵 changsha=臨湘 lingling=泉陵 guiyang=郴 wuling=臨沅 jiujiang=壽春 danyang=宛陵 yuzhang=南昌 wujun=呉 kuaiji=山陰 poyang=鄱陽 qichun=蘄春 xiangyang=襄陽'),
'113':(14157997,'liaodong=襄平 taiyuan=晋阳 xihe=兹氏 wuwei=姑臧 jincheng=榆中 shujun=成都 bajun=江州 yongchang=不韦 wudu=下辨 zitong=梓潼 guanghan=雒 baxi=阆中 qianwei=武阳 jiangyang=江阳 hanjia=汉嘉 zhuti=朱提 yuexi=邛都 fuling=涪陵 nanhai=番禺 yan=蓟 yuyang=渔阳 shanggu=居庸 dai=代郡 liaoxi=阳乐 longxi=襄武 shangdang=壶关 zhangye=觻得 jiuquan=福禄 dunhuang=敦煌'),
'015':(14197631,'luling=西昌'),
'047':(14160256,'yizhou=夷洲')}
cautions={
 'xihe':'西河郡条亦见离石。茲氏为分期参照，需复核内徙年代。',
 'jincheng':'允吾、金城、榆中均在郡条内。保留榆中作走廊节点，不能据此认定全年郡治。',
 'dai':'代郡条首列高柳。现点取代地，须另核汉末治所。',
 'shanggu':'上谷郡条首列沮阳。居庸与沮阳均见于本卷，现点的治所属性待核。',
 'jiuquan':'底表写祿福，郡国志所列福禄，保留异名对照。',
 'danyang':'郡国志可对照宛陵、秣陵。后期建业按项目军政驻地标示。',
 'luling':'西昌为晋代参照，不能直接确定建安时期的郡治。',
 'yizhou':'记载孙吴遣军求夷洲，无法据此证实今地及其西岸泊位。'}
def entries():
    for n,(rev,terms) in volumes.items():
        title='三國志' if n=='047' else '晉書' if n=='015' else '後漢書'
        for term in terms.split():
            k,name=term.split('=')
            yield k,dict(name=name,title=f'《{title}》卷{int(n)}',rev=rev,
                         url=f'https://zh.wikisource.org/w/index.php?oldid={rev}',
                         note=cautions.get(k,'可核地名或辖境，不能单凭县名确定本期开局的郡治与码头。'))
if __name__=='__main__':
    root=Path('build/m421/text')
    root.mkdir(exist_ok=True)
    for n,(rev,terms) in volumes.items():
        p=root/(n+'.html')
        if not p.exists():
            url=f'https://zh.wikisource.org/w/index.php?oldid={rev}'
            subprocess.run(['curl','-fsSL','--max-time','45',url,'-o',p],check=True)
        raw=p.read_text()
        assert f'"wgRevisionId":{rev}' in raw
        body=re.sub('<[^>]*>','',raw)
        for term in terms.split():
            assert term.split('=')[1] in body,term
        print(n,rev,len(terms.split()),'regional names checked',hashlib.sha256(terms.encode()).hexdigest())
