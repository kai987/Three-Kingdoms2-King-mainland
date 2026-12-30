"""Report both seeds. Do not average per-scenario rates."""
from pathlib import Path
import json
from report import ROOT
import sys

def render(data):
    def cell(row,key,percent=False):
        def value(which):
            v=row[which][key]
            return f'{v:.3f}%' if percent else str(v)
        return f"{value('base')} → {value('budget')}"
    lines=['# 全域五年經濟對照','',
        '箭頭左側為上版郡縣財政試行組，右側為本版試行組。每劇本合計兩個種子，欠俸率以兩局合計欠俸人月除以合計應領人月。最後兩欄統計開局只有一兩座城、在指定年末已經沒有城池的勢力。','',
        '| 劇本 | 欠俸率 | 缺金 | 缺糧 | 孤城 ≥40 人的勢力旬 | 冬季缺糧城旬 | 首年失地至零 | 五年失地至零 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for row in data['scenarios']+[dict(case='全圖',**data['metrics'])]:
        assert row.get('samples',2)==2
        cols=[row['case'],cell(row,'arrearsPct',True)]+[cell(row,k) for k in (
            'goldGap','grainGap','isolated40','hungry','loss1','loss5')]
        lines.append('| '+' | '.join(cols)+' |')
    lines+=['','## 分種子檢查','',
        '金與糧欄只計俸祿缺額。峰值是全圖單城在冊人數的最高值，包含暫離城池但仍在原籍的武將。未通過的逐旬門檻沿用原始欄位名，詳細差異見 results.json。','',
        '| 劇本 | 種子 | 欠俸人月 | 缺金 | 缺糧 | 峰值 | 冬季缺糧城旬 | 未通過 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |']
    for row in data['results']:
        cols=[row['case'],str(row['seed'])]+[cell(row,k) for k in ('unpaid','goldGap','grainGap','peak','hungry')]
        cols.append(row['checks']['fail'].replace(',','、') or '通過')
        lines.append('| '+' | '.join(cols)+' |')
    return '\n'.join(lines)+'\n'

if __name__=='__main__':
    text=render(json.loads((ROOT/'results.json').read_text()))
    if '--verify' in sys.argv:
        assert text == (ROOT/'pairs.md').read_text()
    else:
        (ROOT/'pairs.md').write_text(text)
