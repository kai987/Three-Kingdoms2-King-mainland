/* Display preferences stay on the device. A preview link doesn't alter the saved theme. */
'use strict';
(function(root){
 const storageKey='three-kingdoms-interface';
 let theme=location.hash==='#oil'?'oil':location.hash==='#court'?'court':null;
 if(!['oil','court'].includes(theme)){
  try{theme=localStorage.getItem(storageKey);}catch{}
 }
 function apply(value){
  theme=value==='oil'?'oil':'court';
  document.documentElement.dataset.interface=theme;
  for(const el of document.querySelectorAll('[data-interface-choice]'))
   el.setAttribute('aria-pressed',String(el.dataset.interfaceChoice===theme));
 }
 apply(theme);
 window.addEventListener('hashchange',()=>{
  if(['#oil','#court'].includes(location.hash))apply(location.hash.slice(1));
 });
 function appearance(t){
  return '<div class="interface-choice" role="group"><strong>'+t('介面畫風','画面の様式')+'</strong>'+
   [['court','青金宮廷','青金の宮廷'],['oil','歷史油畫','歴史油彩']].map(([id,zh,ja])=>
    '<button type="button" data-interface-choice="'+id+'" aria-pressed="'+(theme===id)+'">'+t(zh,ja)+'</button>').join('')+'</div>';
 }
 function bindAppearance(node){
  for(const b of node.querySelectorAll('[data-interface-choice]'))b.onclick=()=>{
   apply(b.dataset.interfaceChoice);
   if(['#oil','#court'].includes(location.hash))history.replaceState(history.state,'','#'+theme);
   try{localStorage.setItem(storageKey,theme);}catch{}
  };
 }
 const editions={
  stable:['穩定規則','標準ルール','沿用原有糧產與內政，專注調兵與攻守。','従来の収穫と内政で、兵の運用と攻防に集中。'],
  full:['完整經營試行','総合経営・試行','統籌農牧、礦冶、商運、賦役與家族。','農牧・鉱業・交易・賦役と一族をまとめて運営。'],
  custom:['自訂規則','カスタム','自行搭配家族、行軍、土地與經營階段。','一族・行軍・農地と経営の段階を選択。']
 };
 function presetName(s){
  if(!s.localHan && !s.historicalWomen && !s.roads && s.terrain && !s.land && s.support==='off'){
   if(!s.stage&&s.family==='off')return 'stable';
   if(s.stage===30&&s.family==='social')return 'full';
  }
  return 'custom';
 }
 // Use the same controls and dependencies as the advanced settings in the
 // sidebar. Never duplicate a field ID or assemble a second new-game payload.
 function setup({t,get,set,remember}){
  const trigger=document.getElementById('campaign-rules');
  const inputs=document.getElementById('rule-fields');
  const home=inputs.parentElement, after=inputs.nextSibling;
  const caption=()=>{
   const [zh,ja]=editions[presetName(get())];
   trigger.innerHTML='<small>'+t('戰役規則','戦役ルール')+'</small><strong>'+t(zh,ja)+'</strong>';
  };
  caption();
  if(presetName(get())==='custom')remember.custom=get();
  inputs.onchange=()=>{remember.custom=get();caption();};
  trigger.onclick=()=>{
   const picker=document.createElement('dialog');
   picker.id='rule-picker';
   picker.setAttribute('aria-labelledby','rules-heading');
   picker.innerHTML='<header><h2 id="rules-heading">'+t('戰役規則','戦役ルール')+'</h2>'+appearance(t)+'</header>'+
    '<div class="edition-body"><div class="edition-choices">'+Object.entries(editions).map(([k,[zh,ja,copy,desc]])=>
     '<button type="button" data-rules-preset="'+k+'"><strong>'+t(zh,ja)+'</strong><span>'+t(copy,desc)+'</span></button>').join('')+
    '</div><div class="edition-effects" aria-live="polite"></div><div class="edition-form"></div></div>'+
    '<footer><small>'+t('僅影響新戰役。開局後規則隨存檔保留，無法中途切換。','新しい戦役だけに適用。開始後はセーブに記録され、途中で変更できません。')+
    '</small><button type="button" class="primary">'+t('完成','完了')+'</button></footer>';
   document.body.append(picker);
   bindAppearance(picker);
   picker.querySelector('.edition-form').append(inputs);
   const choices=picker.querySelectorAll('[data-rules-preset]');
   function update(key){
    for(const el of choices)el.setAttribute('aria-pressed',String(el.dataset.rulesPreset===key));
    inputs.hidden=key!=='custom';
    const s=get();
    let info=s.stage===30?t('含分層委任、水軍實裝糧及子女任職。','委任の階層化、水軍の積荷と子の任官を含みます。'):
     s.stage?t('依選定的經營階段逐步啟用規則。','選択した経営段階までの機能を有効にします。'):
     t('原有糧產，未啟用分階段經營。','従来の収穫。段階別経営は無効です。');
    const features=[
     s.localHan?t('地方漢官自治與安置','地方自治と難民受入'):'',
     s.historicalWomen?t('增補史傳女性 24 人','史書の女性24人を追加'):'',
     s.roads?t('歷史道路與關隘試行','古道と関所・試行'):'',
     s.terrain?t('十類地形行軍','地形10種'):t('三類地形行軍','地形3種'),
     s.stage>=13?t('農牧面積隨糧食規則啟用','食料と連動して農牧地を有効化'):s.land?t('農牧面積','農牧地'):'',
     s.stage>=28&&s.support==='civic'?t('民政連動家族與人際','民政と一族・人間関係が連動'):
      s.family==='social'?t('家族與人際','一族と人間関係'):s.family==='on'?t('家族婚育','婚姻と子育て'):t('家族關閉','一族なし')
    ];
    if(s.stage>=28)features.push(s.support==='off'?t('協餉關閉','俸給支援なし'):t('跨城協餉','俸給支援'));
    picker.querySelector('.edition-effects').innerHTML='<strong>'+features.filter(Boolean).join(' · ')+'</strong><p>'+info+
     (s.stage||s.land||s.family!=='off'?t(' 試行內容仍在平衡調整中。',' 試行内容は調整中です。'):'')+'</p>';
    caption();
   }
   for(const el of choices)el.onclick=()=>{
    const key=el.dataset.rulesPreset;
    if(key==='custom'){if(remember.custom)set(remember.custom);}
    else set({stage:key==='full'?30:0,family:key==='full'?'social':'off',terrain:true,land:false,support:'off'});
    update(key);
   };
   picker.onchange=()=>update('custom');
   picker.querySelector('footer button').onclick=()=>picker.close();
   picker.onclose=()=>{
    inputs.hidden=false;
    home.insertBefore(inputs,after);
    picker.remove();
    caption();
    trigger.focus({preventScroll:true});
   };
   update(presetName(get()));
   picker.showModal();
   picker.querySelector('[aria-pressed=true][data-rules-preset]').focus({preventScroll:true});
  };
 }
 root.GameCampaignUI={setup,appearance,bindAppearance};
})(globalThis);
