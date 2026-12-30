// Injected only by serve.py --test-lab. The server owns this session's settings.
(()=>{
 'use strict';
 const button=document.createElement('button'),panel=document.createElement('dialog');
 button.id='test-rates';
 button.type='button';
 function label(){button.textContent=globalThis.GameI18n?.locale==='ja'?'テスト設定':'測試參數';}
 label();
 document.addEventListener('game-language-change',label);
 button.setAttribute('aria-haspopup','dialog');
 document.querySelector('.topbar-heading').append(button);
 panel.id='test-lab';
 panel.setAttribute('aria-labelledby','lab-title');
 document.body.append(panel);
 const fields=[
  ['grain','月產糧','月間収穫',0,500],
  ['gold','月商收','月間商収入',0,500],
  ['outbreak','時疫與水災後發疫','季節・水害後の流行',0,500],
  ['speed','行軍及運輸速度','行軍・輸送速度',50,300]
 ];
 const text=(zh,ja)=>GameI18n.locale==='ja'?ja:zh;
 function draw(snapshot){
  const current=snapshot.rates;
  panel.innerHTML='<form><header><h2 id="lab-title">'+text('測試參數','テスト設定')+'</h2><button type="button" data-close>'+text('取消','取消')+'</button></header>'+
   '<p>'+text('只影響這個本機測試服。所有勢力共用，100% 為原值。','このテスト環境内の全勢力に適用。100% が標準値です。')+'</p>'+
   fields.map(([k,zh,ja,lo,hi])=>'<label><span>'+text(zh,ja)+'</span>'+
    '<input type="range" aria-label="'+text(zh,ja)+'" min="'+lo+'" max="'+hi+'" step="1" value="'+current[k]+'">'+
    '<input type="number" required name="'+k+'" min="'+lo+'" max="'+hi+'" value="'+current[k]+'">%</label>').join('')+
   '<p>'+text('產糧與商收從下次結算生效。時疫倍率不影響歷史事件和接觸傳播。行軍速度開局固定，含水路，過橋與換乘仍計時。','収入は次の決算から反映。流行倍率は歴史イベントと接触感染には影響しません。行軍速度は開始時に固定し、渡橋・乗換時間は別計算です。')+'</p>'+
   '<p>'+text('本局速度','現在の速度')+' '+snapshot.active_speed+'% · '+text('雲端停用。測試存檔需用相同速度讀取。','クラウド無効。同じ速度でテストセーブを読み込んでください。')+'</p>'+
   '<output role="status"></output><footer><button data-reset type="button">'+text('恢復 100%','標準に戻す')+'</button>'+
   '<button class="primary" type="submit">'+text('套用','適用')+'</button></footer></form>';
  const form=panel.querySelector('form');
  form.querySelector('[data-close]').onclick=()=>panel.close();
  const labels=form.querySelectorAll('label');
  for(const label of labels){
   const [range,input]=label.querySelectorAll('input');
   range.oninput=()=>{input.value=range.value;};
   input.oninput=()=>{if(input.validity.valid)range.value=input.value;};
  }
  form.querySelector('[data-reset]').onclick=()=>{
   for(const input of form.querySelectorAll('input'))input.value='100';
  };
  form.onsubmit=async event=>{
   event.preventDefault();
   if(busy)return;
   const rates=Object.fromEntries(fields.map(([k])=>[k,form.elements[k].valueAsNumber]));
   setBusy(true);
   try{
    const next=await request('/api/test-rates',{revision:snapshot.revision,rates},{refreshOnConflict:false});
    view=await request('/api/state');
    render();
    panel.close();
    notice(next.active_speed!==rates.speed?text('參數已套用，速度於下局生效。','速度は次回開始時から適用。'):text('測試參數已套用。','テスト設定を適用しました。'));
   }catch(err){form.querySelector('output').textContent=err.message;}
   finally{setBusy(false);}
  };
 }
 panel.onkeydown=event=>event.stopPropagation();
 button.onclick=async()=>{
  if(busy||!view)return;
  setObserverPlaying(false);
  try{
   const snapshot=await request('/api/test-rates');
   draw(snapshot);
   panel.showModal();
  }catch(err){notice(err.message,true);}
 };
})();
