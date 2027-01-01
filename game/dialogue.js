/* Deterministic, display-only exchanges. Facts remain in events/presentation. */
'use strict';
(function(root){
 const ROLES={ruler:['君主','君主'],officer:['執行武將','実行武将'],messenger:['傳令','伝令'],clerk:['書吏','書記'],merchant:['商人','商人'],doctor:['醫者','医師'],teacher:['學師','学問所の師'],recruit:['應募者','応募者'],soldier:['軍士','兵士'],steward:['庫吏','倉庫係'],attendant:['草廬童子','草庵の童子']};
 const pick=(language,tc,ja)=>language==='ja'?ja:tc;
 const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 function context(view={},language='zh-Hant',i18n){
  const tr=value=>i18n?.t?i18n.t(String(value??''),language):String(value??'');
  const officers=view.game?.officers||{},library=view.catalog?.library||[],staff=view.game?.extension?.civil_staff?.people||{};
  function person(id,fallback='officer',snapshot){
   const runtime=officers[String(id)]||Object.values(officers).find(row=>row.person_id===id),entry=library.find(row=>row.person_id===id||String(row.id)===String(id));
   const civil=staff[id]||Object.values(staff).find(row=>row.id===id);
   const personId=runtime?.person_id||entry?.person_id||civil?.id||(typeof id==='string'&&/^clerk-\d{6,12}$/.test(id)?id:null);
   const rawName=snapshot?.name||view.catalog?.names?.[String(id)]||entry?.name||civil?.name||(runtime&&view.catalog?.names?.[String(Object.entries(officers).find(([,o])=>o===runtime)?.[0])]);
   return personId&&rawName?{role:fallback,personId,name:tr(rawName),...((snapshot?.portrait||civil?.portrait)?{portrait:snapshot?.portrait||civil.portrait}:{})}:role(fallback);
  }
  function role(key){return {role:key,name:pick(language,...(ROLES[key]||ROLES.officer))};}
  const city=id=>tr(view.catalog?.cities?.find(row=>row.id===id)?.name||pick(language,'此城','この都市'));
  const faction=id=>tr((view.catalog?.factions||[]).find(row=>row.id===id)?.display_name||(view.catalog?.factions||[]).find(row=>row.id===id)?.name||pick(language,'本方','自軍'));
  return {person,role,city,faction,tr,t:(tc,ja)=>pick(language,tc,ja),language,view};
 }
 if(typeof module==='object'&&module.exports){
  require('./map-canal-data.js');
  require('./map-history.js');
 }
 // Every event has an explicit exchange; no historical quotation is implied.
 const {choices,proposals}=(typeof module==='object'&&module.exports?require('./events.js'):root.GameEvents)||{};
 // A participant may have died or surrendered. Read the actual branch and
 // settled amounts from the receipt, without putting words in their mouth.
 function choiceExchange(chapter,c,d){
  const decision=c.t(...(d.branch==='diverge'?chapter.alternative:chapter.title));
  let reply=c.t('已記入本月紀事，轉告各城。','今月の記録に残し、各都市へ知らせます。');
  if(d.gold<0)reply=c.t(`庫中已撥金${-d.gold}，支出已入帳。`,`金${-d.gold}を支出し、帳簿に記しました。`);
  else if(d.grain<0)reply=c.t(`倉中少了${-d.grain}糧，須重算可用軍糧。`,`兵糧が${-d.grain}減りました。備蓄を調べ直します。`);
  else if(d.troops>0)reply=c.t(`已有${d.troops}人轉入預備兵。`,`${d.troops}人を予備兵に編入しました。`);
  return [['messenger',c.t(`${c.place}傳來消息，${decision}。`,`${c.place}から「${decision}」との報せです。`)],['clerk',reply]];
 }
 const EVENTS={
  ...Object.fromEntries(Object.entries(proposals||{}).map(([kind,plan])=>[kind,c=>[
   ['messenger',c.t(`${c.place}呈上《${plan.title[0]}》工議。`,`${c.place}から「${plan.title[1]}」の工事案が届きました。`)],
   ['clerk',c.t('此為估算，尚未徵調。可在該城「軍議 · 工程」核對庫存後動工。','試算のため、まだ徴発しません。現地の「軍議・工事」で在庫を確認して着工できます。')]
  ]])),
  ...Object.fromEntries(Object.entries(choices||{}).map(([kind,chapter])=>[kind,(c,d)=>choiceExchange(chapter,c,d)])),
  ...Object.fromEntries(Object.entries(root.GameCanalData||{}).map(([id,w])=>[id,c=>[
   ['messenger',c.t(`${w.name}開工了，工期預計${w.months}個月。`,`${w.name}が着工しました。工期は${w.months}か月の予定です。`)],
   ['clerk',c.view.catalog?.map_epidemics?.seasonal?
    c.t('工役已從各地務農人手中扣除，完工後再歸田。','工事に出た者は農作業を離れ、竣工後に田畑に戻ります。'):
    c.t('工期和徵調人數都記在運河簿中。','工期と動員数は運河の台帳に記しました。')]
  ]])),
  ...Object.fromEntries(Object.entries(root.GameMapHistory?.embassy||{}).map(([id,stop])=>[id,c=>[
   ['messenger',c.t(`使團送來了「${stop.title[0]}」的見聞。`,`使節団から「${stop.title[1]}」の報告が届きました。`)],
   ['clerk',c.t('已附上使團航線，可對照查閱。','使節の航路を添えました。地図と照らし合わせてご覧ください。')]
  ]])),
  campaign_start:(c,d)=>[['messenger',c.t('各城名冊與軍需已呈上，請下達本旬方略。','各都市の名簿と軍需をお届けしました。今旬の方針をご指示ください。')],['subject',c.t('先察城防與人才，再定進退。諸將各守其職。','まず城の守りと人材を見よう。諸将はそれぞれの務めを果たせ。')]],
  officer_appeared:c=>[['messenger',c.t(`${c.subject.name}已在${c.place}現身，可遣人尋訪。`,`${c.subject.name}が${c.place}に現れました。使者を遣わして訪ねられます。`)],['clerk',c.t('已記入待訪名冊，是否登用仍須當面相詢。','在野の名簿に記しました。仕官の意思は本人にお尋ねください。')]],
  recruit_success:c=>[['actor',c.t('願請閣下出仕，共理軍民之事。','どうか仕官し、共に軍と民を支えていただきたい。')],['subject',c.t('既蒙相邀，願盡己力。','お招きに応じ、力を尽くしましょう。')]],
  recruit_failure:c=>[['actor',c.t('可願出仕，助我方一臂之力？','我らに仕え、お力添えいただけますか。')],['subject',c.t('此番尚難從命，請容我再作考量。','このたびはお受けできません。今しばらく考えさせてください。')]],
  defection:c=>[['actor',c.t('若願轉投本方，當與諸將一同任事。','我らのもとへ移られるなら、諸将と共に働いていただきたい。')],['subject',c.t('我意已決，今後願效力於此。','決心はつきました。これよりお力になりましょう。')]],
  diplomacy_result:(c,d)=>[['subject',d.success===false?c.t('對方未接受本次交涉。','相手は今回の交渉に応じませんでした。'):c.t('已收到對方回覆，謹呈交涉結果。','先方から返答がありました。交渉結果をご報告します。')],['clerk',c.t('交涉結果已記入戰報。','交渉結果を報告に記しました。')]],
  officer_death:c=>[['messenger',c.t(`${c.subject.name}已逝，謹此稟告。`,`${c.subject.name}が亡くなられました。謹んでご報告します。`)],['clerk',c.t('請收整遺留軍務，按實際名冊交接。','残る軍務を整理し、名簿に従って引き継ぎましょう。')]],
  succession:c=>[['messenger',c.t(`眾務待理，請${c.subject.name}接掌軍政。`,`軍政の引き継ぎを、${c.subject.name}にお願いいたします。`)],['subject',c.t('當承此任，與諸將共守基業。','この務めを引き受け、諸将と共に基盤を守ろう。')]],
  faction_ended:c=>[['messenger',c.t('一方勢力已退出戰局，疆界又有變動。','一つの勢力が戦役から退き、情勢が変わりました。')],['clerk',c.t('已按當前歸屬重整名冊，請察看鄰境。','現在の所属に従い名簿を整理しました。周辺の情勢をご確認ください。')]],
  faction_founded:c=>[['subject',c.t('眾人既已聚集，當共同守土安民。','皆が集まったからには、共に土地と民を守ろう。')],['messenger',c.t('起兵已成，城池與人員以本次實際配置為準。','挙兵が成立しました。都市と人員は今回の実際の配置をご確認ください。')]],
  faction_founding_skipped:c=>[['messenger',c.t('城池或人員情勢已變，此番未能起兵。','都市または人員の状況が変わり、今回は挙兵に至りませんでした。')],['clerk',c.t('仍按現有戰局辦理，不另行改置人員。','現在の戦況に従って処理し、人物の配置を別途変更しません。')]],
  faction_coup:c=>[['messenger',c.t('營中發生奪權，原有主導者已被取代。','陣営で政変が起き、それまでの指導者が退けられました。')],['subject',c.t('軍政由我接掌，諸部聽令。','これより軍政を掌握する。各部隊は命に従え。')]],
  faction_coup_skipped:c=>[['messenger',c.t('原定奪權的條件已不成立。','政変の実行条件がそろいませんでした。')],['clerk',c.t('人物仍按現有戰局處置，未另行發動政變。','人物は現在の戦況に従い、別途の政変は起こしていません。')]],
  historical_guandu:c=>[['messenger',c.t('官渡前線已傳來戰報，曹、袁兩軍正式交兵。','官渡の前線から報告です。曹操軍と袁紹軍が交戦態勢に入りました。')],['subject',c.t('先核對前線兵糧與行軍路線，再定攻守。','前線の兵糧と行軍路を確かめ、攻めるか守るかを決めよう。')]],
  historical_sun_liu_alliance:c=>[['subject',c.t('兩家既已結盟，當合力抵禦曹軍。','同盟を結んだ以上、力を合わせて曹操軍に対抗しよう。')],['other',c.t('願守此約，諸軍仍各依本方號令。','盟約を守ろう。諸軍は引き続き、それぞれの指揮に従う。')]],
  historical_sun_liu_marriage:c=>[
   ['subject',c.t('今日兩家結親，願孫劉和好長久。','今日、両家は縁を結んだ。これからも孫家と劉家が親しくあれるよう願おう。')],
   ['other',c.t('我今日到此，往後願與諸位同心。','今日からこちらで暮らします。これからは皆さまと心を合わせていきたいと思います。')]
  ],
  historical_cao_southern_campaign:c=>[['subject',c.t('傳令各軍，整備南下所需兵糧。','各軍に伝えよ。南征に備えて兵糧を整えよ。')],['messenger',c.t('已傳令備戰，待各部依實際條件出發。','出陣の準備を伝えました。条件の整った部隊から出発します。')]],
  historical_tongguan:c=>[['messenger',c.t('潼關前線戰事已起，請留意曹軍與關中各軍動向。','潼関で戦いが始まりました。曹操軍と関中の諸軍の動きにご注意ください。')],['subject',c.t('查明關口與軍糧，再令諸軍進退。','関の守りと兵糧を確かめ、諸軍の進退を決めよう。')]],
  historical_sun_liu_alliance_ended:c=>[['messenger',c.t('孫劉盟約已解，雙方可再對彼此出征。','孫権と劉備の同盟が解け、互いに出陣できるようになりました。')],['clerk',c.t('先核對現有城防與兵力，再定部署。','現在の守りと兵力を確認してから、配置を決めましょう。')]],
  historical_yiling:c=>[['messenger',c.t('荊州爭端未息，夷陵前線已開戰。','荊州をめぐる争いが収まらず、夷陵の戦いが始まりました。')],['subject',c.t('核對道路與軍糧，按敵我形勢決定進退。','進軍路と兵糧を確かめ、敵味方の状況に応じて進退を決めよう。')]],
  historical_xiang_river_boundary:c=>[
   ['subject',c.t('南郡、零陵與武陵歸我方。荊州邊界既定，兩軍各守其地。','南郡・零陵・武陵は我らが治める。荊州の境が定まったからには、互いにその地を守ろう。')],
   ['other',c.t('江夏、長沙與桂陽交由我方治理。今日重訂盟約，各自罷兵。','江夏・長沙・桂陽は我らが治める。盟約を結び直し、双方の軍を退こう。')]],
  historical_hefei:c=>[
   ['subject',c.t('且看淮南守備如何。各部清點兵糧，備好北上路線。','淮南の守りを探れ。各隊は兵糧を数え、北上の経路を確かめよ。')],
   ['messenger',c.t('已查明渡口，諸軍等候出征命令。','渡し場を確認しました。諸軍は出陣の命を待っています。')]
  ],
  historical_hefei_defense:c=>[
   ['messenger',c.t('孫權軍已抵城下，前線守軍等候號令。','孫権軍が城下に到着しました。前線の守備隊は命を待っています。')],
   ['subject',c.t('依城布陣，先看清敵軍的進路。','城を背に陣を敷け。まず敵軍の進路を見極める。')]
  ],
  historical_hanzhong_preparation:c=>[
   ['messenger',c.t('法正請議漢中，北路沿途的城防與糧道已呈上。','法正が漢中攻略を進言しました。北への経路と兵糧の運び方をご報告します。')],
   ['subject',c.t('先在蜀北整備兵糧，待諸軍齊備再議出征。','まず蜀北で兵糧を整え、諸軍の用意ができてから出陣を決めよう。')]
  ],
  historical_hanzhong:c=>[
   ['subject',c.t('漢中諸道狹險，各軍先算清所需兵糧。','漢中への道は険しい。各軍、必要な兵糧を確かめよ。')],
   ['messenger',c.t('前線已備行軍圖，請按兵力與路況下令。','前線の行軍図を用意しました。兵力と道の状況を見てご指示ください。')]
  ],
  historical_dingjun:c=>[
   ['subject',c.t('先察山勢，諸隊聽我號令。','まず山の地形を見よ。各隊、私の合図を待て。')],
   ['other',c.t('穩住陣腳，且看敵軍如何進兵。','陣を崩すな。敵の出方を見極めるぞ。')]
  ],
  historical_nanzhong:c=>[
   ['subject',c.t('南中道路艱險，諸軍循現有糧道前進。','南中の道は険しい。諸軍は補給路を確かめながら進め。')],
   ['other',c.t('且守住各郡要道，待探明蜀軍來路。','各郡の要路を守れ。蜀軍がどこから来るか見定めよう。')]
  ],
  historical_liaodong:c=>[
   ['subject',c.t('遣軍討遼東。先查遼西沿途補給，再議何時出征。','遼東へ軍を遣わす。遼西までの補給を調べてから、出陣の時を決めよ。')],
   ['other',c.t('臣會先察道路與守軍，按實際軍情調度。','まず道と守備隊を調べ、実際の戦況に合わせて兵を動かします。')]
  ],
  historical_wu_funan:c=>[
   ['subject',c.t('海路遙遠，使者可備足了舟糧？','海路は長い。使者の船と糧は足りているか。')],
   ['other',c.t('待風向轉順，便可從交州揚帆。','風向きが変わり次第、交州を出帆できます。')]
  ],
  historical_xiping_revolt:c=>[
   ['subject',c.t('傳令諸營，集結於西平！','各陣に伝えよ。西平に集まれ！')],
   ['other',c.t('先護住湟水沿岸的百姓，再遣人勸降。','まず湟水沿いの民を守り、その上で降伏を勧めよう。')]
  ],
  historical_jiuzhen_revolt:c=>[
   ['subject',c.t('交趾、九真告急，卿當前往察看。','交趾と九真から急報だ。現地へ赴いてくれ。')],
   ['other',c.t('臣願先聽鄉里疾苦，再議安民之策。','まず民の苦しみを聞き、安んずる策を講じます。')]
  ],
  historical_youzhou_pacification:c=>[
   ['subject',c.t('先遣使招撫幽州諸部，勿擾願歸之眾。','まず使者を送り、幽州の諸部族をなだめよ。帰順を願う者を脅かしてはならぬ。')],
   ['other',c.t('北地仍須設防，我會守住漁陽一帶的要道。','北方の守りも欠かせません。漁陽周辺の要路を固めます。')]
  ],
  historical_dong_zhuo_coalition:c=>[
   ['subject',c.t('關東諸軍既已響應，請各報兵力與軍糧。','関東の諸軍が呼応した。各軍の兵力と兵糧を知らせてほしい。')],
   ['other',c.t('我軍據河內，先察渡口，再議進兵洛陽。','我が軍は河内にいる。渡し場を調べてから洛陽へ進むか決めよう。')]
  ],
  historical_dong_zhuo_relocation:c=>[
   ['subject',c.t('傳令，天子與百官即日西行，近衛沿途護駕。','天子と百官はただちに西へ。近衛は道中の車駕を守れ。')],
   ['messenger',c.t('車隊已離開洛陽，正往長安。百姓也奉命向西遷徙。','車列は洛陽を出て、長安へ向かっています。住民にも西へ移る命が下りました。')]
  ],
  historical_sun_jian_jingzhou:c=>[
   ['subject',c.t('向荊州進兵前，先探沿江守備與糧道。','荊州へ兵を進める前に、川沿いの守りと補給路を調べよ。')],
   ['other',c.t('襄陽不可失守，傳令各郡留意孫軍動向。','襄陽は失えぬ。孫堅軍の動きを見張るよう各郡に伝えよ。')]
  ],
  historical_yanzhou_counteroffensive:c=>[
   ['subject',c.t('兗州局勢已變，先點明可調之兵，再議回攻濮陽。','兗州の情勢が変わった。動かせる兵を確かめてから濮陽への反攻を考えよう。')],
   ['other',c.t('留守諸城也要有人照料，勿把守軍盡數調走。','留守の城を守る兵も必要です。守備の兵をすべて動かしてはなりません。')]
  ],
  historical_welcome_han_emperor:c=>[
   ['other',c.t('天子東返，當先備使節與朝廷所需的糧秣。','天子が東へお帰りになる今、まず使節と朝廷に届ける兵糧を整えるべきです。')],
   ['subject',c.t('先查洛陽至許縣的道路，奉迎之事須慎重安排。','洛陽から許県までの道を確かめよ。お迎えの手はずは慎重に整えよう。')]
  ],
  historical_xiapi_expedition:c=>[
   ['subject',c.t('先探通往下邳的道路，再按各城情勢安排東征。','まず下邳へ通じる道を調べよ。各城の情勢を見て東征の手はずを整えよう。')],
   ['other',c.t('令諸將整備城防，曹軍從何處進兵，探明再報。','諸将に城の守りを固めさせよ。曹操軍がどこから進むか、探って報告せよ。')]
  ],
  historical_runan_uprising:c=>[
   ['subject',c.t('汝南已起兵，願為袁公牽制曹軍。','汝南で兵を挙げました。袁公に呼応し、曹操軍を引きつけましょう。')],
   ['other',c.t('汝南既應，曹操須分兵顧後。','汝南が呼応すれば、曹操も背後に兵を割かざるを得まい。')]
  ],
  historical_runan_first_mission:c=>[
   ['subject',c.t('玄德，劉辟已在汝南起兵。你率本部往援，牽制許南。','玄徳、汝南で劉辟が兵を挙げた。自らの兵を率いて許の南を衝いてくれ。')],
   ['other',c.t('我這就整備人馬，赴汝南與劉辟會合。','兵を整え、汝南で劉辟と合流しましょう。')]
  ],
  historical_runan_cao_ren:c=>[
   ['subject',c.t('汝南這一路已逼退劉備，整隊守住渡口。','劉備軍は退いた。隊列を整え、渡し場を押さえよ。')],
   ['other',c.t('收攏餘眾，回袁營復命。','残兵を集めよ。袁紹の陣へ戻り、戦況を伝える。')]
  ],
  historical_runan_second_mission:c=>[
   ['subject',c.t('若能南連劉景升，曹軍便須分顧荊州。願領本部再往汝南。','南の劉景升と結べば、曹操は荊州にも備えねばなりませぬ。再び汝南へお遣わしください。')],
   ['other',c.t('准議。玄德仍率所部南行。','よかろう。玄徳、自らの兵を率いて南へ向かえ。')]
  ],
  historical_runan_liu_pi_joins:c=>[
   ['subject',c.t('我軍已到汝南，請將軍與我一同迎敵。','我が軍は汝南に着いた。どうか共に敵を迎え撃ってほしい。')],
   ['other',c.t('我熟悉此地道路，願率本部與將軍合力抗曹。','この辺りの道はよく知っています。配下を率い、共に曹操軍と戦いましょう。')]
  ],
  historical_runan_gong_du_joins:c=>[
   ['subject',c.t('今日再到汝南，還望將軍與我並肩守城。','再び汝南に来た。どうか共にこの城を守ってほしい。')],
   ['other',c.t('我已召集本部，願與將軍合兵守城。','配下は集めてあります。兵を合わせて城を守りましょう。')]
  ],
  historical_runan_cai_yang_defeated:c=>[
   ['other',c.t('蔡陽已戰死，來軍退了。','蔡陽は戦死し、敵軍は退きました。')],
   ['subject',c.t('清點傷兵，守住汝南各處要道。','負傷者を確かめ、汝南に通じる要路を押さえよ。')]
  ],
  historical_runan_cao_expedition:c=>[
   ['subject',c.t('官渡戰事已定，我親率所部南下汝南。','官渡の戦いは決した。私自ら兵を率いて汝南へ向かう。')],
   ['messenger',c.t('前軍已出發，沿途軍情會陸續回報。','先陣は出発しました。道中の戦況は逐次ご報告します。')]
  ],
  historical_runan_liu_biao_refuge:c=>[
   ['subject',c.t('曹軍已至汝南，我率所部南來，願為荊州守備。','曹操軍が汝南に迫り、配下を率いて南へ参りました。荊州の守りをお任せいただきたい。')],
   ['other',c.t('我會接應諸軍，請先往義陽駐守。','貴軍を受け入れよう。まずは義陽に駐屯していただきたい。')]
  ],
  historical_liyang_campaign:c=>[
   ['subject',c.t('北渡前先清點軍糧，東郡與河內都要察看。','北へ渡る前に兵糧を確かめよ。東郡と河内の様子も調べておけ。')],
   ['other',c.t('曹軍有北進之勢，請與袁譚通報沿河軍情。','曹操軍に北進の動きがある。川沿いの情勢を袁譚に知らせよ。')]
  ],
  historical_three_visits:c=>[
   ['other',c.t('諸葛孔明熟察天下大勢，將軍不妨親往一見。','諸葛孔明は天下の情勢に通じています。将軍自らお訪ねになってはいかがでしょう。')],
   ['subject',c.t('既是賢士，我便備禮前往，請教荊州與益州之事。','賢人と聞けば、礼を整えて私から訪ねよう。荊州と益州のことを聞いてみたい。')]
  ],
  historical_three_visits_first:c=>[
   ['attendant',c.t('先生一早出門，今日何時回來，我也不知。','先生は朝早く出かけました。今日はいつお戻りになるか、私にも分かりません。')],
   ['subject',c.t('有勞轉告，劉備曾來拜訪。改日當再來請教。','劉備が訪ねたとお伝え願いたい。日を改めて、また教えを請いに参ろう。')]
  ],
  historical_three_visits_second:c=>[
   ['attendant',c.t('先生尚未歸來。將軍若有話，我可代為轉達。','先生はまだお戻りになりません。よろしければ、ご伝言を承ります。')],
   ['subject',c.t('那便留下這封信。我想親聽先生的見解，下次還會來。','では、この書状を預けよう。先生の考えをじかに伺いたい。また参る。')]
  ],
  historical_longzhong:c=>[
   ['subject',c.t('今日終得與先生一席談。漢室衰微，我雖兵少，仍想安定百姓。願聞先生有何方略。','ようやく先生にお目にかかれた。漢室は衰え、私の兵は少ない。それでも民を安んじたい。先生のお考えをお聞かせいただけないか。')],
   ['other',c.t('將軍三次親來，我怎能再留在草廬？我願隨將軍出山。','三度も足を運ばれては、草庵にとどまるわけには参りません。お供いたします。')],
   ['other',c.t('請將軍屏退左右，容我展開這幅輿圖。','人払いをお願いいたします。この地図を広げてお話ししましょう。')]
  ],
  historical_arc_southrevolt:(c,d)=>[
   ['messenger',c.t('單于，營外各部為徵兵之事爭執不下。','単于、徴兵を巡って陣の外で諸部が争っております。')],
   ['other',d.branch==='record'?c.t('父親遇害了。傳令各隊，收攏人馬，莫再北行。','父上が討たれた。兵を集めよ。もう北へは戻れぬ。'):c.t('我帶親兵守住大帳。','親衛を率いて本営を守る。')]
  ],
  historical_arc_southescort:(c,d)=>[
   ['messenger',c.t('天子的車駕還在河邊，追兵就快到了！','天子の御車はまだ川辺です。追っ手が迫っています！')],
   ['subject',d.branch==='record'?c.t('隨我迎上去，為車駕讓出一條路。','続け。御車の通り道を開くぞ。'):c.t('守住營門，不得擅離。','陣の門を守れ。持ち場を離れるな。')]
  ],
  historical_arc_southcourt:(c,d)=>[
   ['messenger',c.t('魏王請單于到鄴城相見。','魏王が単于を鄴へお招きです。')],
   ['subject',d.branch==='record'?c.t('我留在鄴城，部中之事就託付去卑。','私は鄴に留まろう。部衆のことは去卑に任せる。'):c.t('部中尚有要事，請替我辭謝魏王。','部内に大事がある。魏王には辞退の旨を伝えてくれ。')]
  ],
  historical_arc_pallava:(c,d)=>[
   ['messenger',c.t('從建志城回來的商人說，南方已有帕拉瓦家的施地銅版。','カーンチーから戻った商人の話では、南方ではパッラヴァ家が寄進を銅板に記しているそうです。')],
   ['clerk',d.branch==='record'?c.t('待我把商旅所見記入城中簿冊。','商人の見聞を当地の記録に残しましょう。'):
    c.t('請撥給盤纏，派人沿商道查訪。','旅費をいただき、街道に人を遣わして確かめましょう。')]
  ],
  historical_arc_zhuo:(c,d)=>[
   ['other',c.t('玄德，張世平、蘇雙留下這筆資財，鄉里願相隨的人也都到了。','玄徳、張世平と蘇双が資金を置いていった。郷里の者も集まっている。')],
   ['subject',d.branch==='record'?c.t('雲長，請你點齊人馬。我去向兩位先生道謝。','雲長、人馬をそろえてくれ。私はお二人に礼を述べてこよう。'):
    c.t('先把鄉里的老弱安頓好，出兵的事容後再議。','まず郷里の年寄りや子供を守ろう。出陣はその後だ。')]
  ],
  historical_arc_zoujing:(c,d)=>[
   ['other',c.t('玄德，州郡正徵義兵。你在涿縣募得的人馬，可願與我同行？','玄徳、州郡では義勇兵を募っている。涿県の兵を率いて、私と共に来てくれぬか。')],
   ['subject',d.branch==='record'?c.t('備願聽校尉調遣。請告知會師之處。','校尉のご指図に従います。合流の場所をお知らせください。'):
    c.t('涿縣守備空虛，恕備不能遠行。','涿県の守りが手薄です。遠出はご容赦ください。')]
  ],
  historical_arc_guangyang:(c,d)=>[
   ['messenger',c.t('薊城急報！廣陽黃巾已衝到官署前了！','薊から急報です！ 広陽の黄巾勢が官衙の前まで押し寄せました！')],
   ['clerk',d.branch==='record'?c.t('刺史郭勳、太守劉衞遇害。請即傳令諸門，收攏守卒。','刺史の郭勲と太守の劉衛が殺害されました。各門に伝令を出し、守備兵を集めましょう。'):
    c.t('官署已增派守衛，吏民正從側門撤離。','官衙の警備を増やしました。役人と住民は脇門から避難中です。')]
  ],
  historical_arc_zhoumu:(c,d)=>[
   ['subject',c.t('刺史威輕，難以制亂。請選重臣為州牧，鎮撫一方。','刺史の権限では乱を鎮められませぬ。重臣を州牧に任じ、各地の治安を委ねては。')],
   ['messenger',d.branch==='record'?c.t('朝廷已納其議，命劉焉牧益州、劉虞牧幽州。','朝廷は進言を容れ、劉焉を益州牧に、劉虞を幽州牧に任じました。'):
    c.t('朝議未決，各州暫依舊制行事。','朝議はまとまらず、各州はひとまず従来の制度を保ちます。')]
  ],
  historical_arc_xiyu:(c,d)=>[
   ['messenger',c.t('陛下，鄯善、龜茲、于闐三國使者在殿外候見。','陛下、鄯善・亀茲・于闐の使節が拝謁を願っております。')],
   ['subject',d.branch==='record'?
    c.t('千里越沙而來，當厚禮相待。選使者隨他們西行，代朕問候三國之王。','砂漠を越えて来た客人だ。手厚くもてなせ。帰路には使者を伴わせ、三国の王に朕の挨拶を届けよ。'):
    c.t('河西驛路久未修葺。先備足沿途水草，待驛路修妥，再遣使西行。','河西の駅路は荒れている。まず沿道の水とまぐさを確保せよ。使者を送るのは道が整ってからだ。')]
  ],
  historical_arc_ganlu:(c,d)=>d.branch==='record'?[
   ['messenger',c.t('陛下曾言「司馬昭之心，路人所知也」。王沈、王業已先馳告司馬昭，賈充領兵攔在南闕。','陛下は「司馬昭の心は道行く者さえ知っている」と仰せでした。王沈と王業が司馬昭に密告し、賈充が南闕に兵を出したのです。')],
   ['messenger',c.t('成濟問該如何是好，賈充答道，司馬公養兵正為今日。成濟便舉戈直刺御輦，陛下遇弒了！','成済が指図を仰ぐと、賈充は「司馬公が兵を養ったのは今日のためだ」と。成済は戈を突き出し、車上の陛下を手にかけました！')]
  ]:[
   ['messenger',c.t('王經再三進諫，說宮中衛士太少，出了宮門便再無退路。','王経は繰り返し諫めました。宮中の衛兵はわずかで、門を出ればもう引き返せぬと。')],
   ['subject',c.t('王經所言有理。眾寡懸殊，今日若出宮，徒使將士送命。收劍，罷兵。','王経の言う通りだ。この兵の差で宮中を出れば、兵をいたずらに死なせるだけだ。剣を納め、兵を退こう。')]
  ],
  historical_arc_longzhong:(c,d)=>[
   ['other',c.t('曹操挾天子以令諸侯，眼下不可爭鋒。孫權據江東，地險而民附，可以為援，不可圖也。','曹操は天子を擁して諸侯を制しています。今は戦えません。江東の孫権は地の利と民心を得ています。敵に回さず、味方につけるべきです。')],
   ['other',c.t('將軍若跨有荊、益，守住險要，西和諸戎，南撫夷越，外結好孫權，內修政理。天下一變，荊州可向宛、洛，益州可出秦川。','荊州と益州の要害を押さえ、西と南の諸族と和し、孫権と結んで政を整えましょう。機が来れば荊州から宛・洛陽へ、益州から秦川へ進めます。')],
   ['subject',d.branch==='record'?c.t('善！先依先生之計，立足荊州，再圖益州。','よし、先生の策に従おう。まず荊州に足場を築き、次いで益州を目指す。'):
    c.t('先生所言，我當銘記。眼下先犒賞守軍，結援之事容後再議。','先生の言葉は胸に刻もう。今は守備兵をねぎらい、提携の話は後日改めよう。')]
  ],
  historical_yizhou_campaign:c=>[
   ['subject',c.t('先核對涪城兵糧，沿途關隘也要派人探查。','まず涪城の兵糧を確かめよ。道中の関所にも偵察を出せ。')],
   ['other',c.t('北面各城務必戒備，成都守軍暫且待命。','北の諸城は警戒を怠るな。成都の守備軍は当面、待機せよ。')]
  ],
  historical_xiangfan:c=>[
   ['subject',c.t('北上之前，先探章陵與襄陽的進路。諸隊看好漢水水勢。','北上する前に、章陵と襄陽への道を調べよ。各隊は漢水の水位にも気を配れ。')],
   ['other',c.t('傳令守軍檢點城防，再查援軍可走哪條路。','守備軍に城の守りを点検させよ。援軍が通れる道も調べておけ。')]
  ],
  historical_memorial:c=>[
   ['subject',c.t('臣請北駐漢中，先整軍備糧，再候出師之機。','漢中に兵を進め、まず軍と兵糧を整え、出師の機を待ちたいと存じます。')],
   ['other',c.t('此表朕已覽過，漢中的軍糧與留守務必妥善安排。','上表は読んだ。漢中の兵糧と留守の手配は、くれぐれも頼む。')]
  ],
  historical_longyou_response:c=>[
   ['subject',c.t('南安、天水、安定遣使前來。傳令軍中，接應三郡來人。','南安・天水・安定から使者が来た。三郡から来る者を迎えるよう、各陣に伝えよ。')],
   ['other',c.t('三郡消息已達漢中，請丞相調兵接應。','三郡の知らせは漢中に届きました。丞相、援軍の手配をお願いいたします。')]
  ],
  historical_wuzhang:c=>[
   ['subject',c.t('斜谷路遠，令各營算清往返所需的兵糧。','斜谷の道は遠い。各営に往復で必要な兵糧を見積もらせよ。')],
   ['other',c.t('先守渭水要道，候蜀軍動向明朗再定進退。','まず渭水の要路を守れ。蜀軍の動きが明らかになってから進退を決めよう。')]
  ],
  historical_gaopingling:c=>[
   ['subject',c.t('我將上奏請罷曹爽所掌軍職，請諸官各守職分。','曹爽の軍職を解くよう上奏する。諸官はそれぞれの務めを守ってほしい。')],
   ['other',c.t('先核對朝廷詔命，諸部不可擅自調動。','まず朝廷の詔を確かめよ。各部隊は勝手に動くな。')]
  ],
  historical_wuhuan_expedition:(c,d,ids,row)=>row.month===9?[
   ['messenger',c.t('白狼山的戰報已到。曹軍由柳城還師。','白狼山の戦報が届きました。曹操軍は柳城から帰還します。')]
  ]:[
   ['subject',c.t('田疇熟悉北路，諸軍到遼西集結。','田疇は北の道に詳しい。諸軍を遼西に集めよ。')],
   ['other',c.t('願領先鋒。軍糧到齊便向柳城進兵。','先鋒を承ります。兵糧がそろい次第、柳城へ向かいましょう。')]
  ],
  historical_goguryeo_expedition:c=>[
   ['subject',c.t('諸軍從玄菟出發，沿山路向丸都進兵。','諸軍は玄菟から山道を進み、丸都へ向かう。')],
   ['other',c.t('請先備足軍糧。高句麗守軍若退走，我軍須即時查明去向。','兵糧を整えましょう。高句麗の守軍が退けば、直ちにその行方を確かめます。')]
  ],
  historical_wu_southern_mission:c=>[
   ['messenger',c.t('宣化從事朱應與中郎康泰已奉命登舟。','宣化従事の朱応と中郎の康泰は、命を受けて乗船しました。')],
   ['clerk',c.t('船隊將在呂宋北岸靠泊，再向西經林邑前往扶南。','船団はルソン北岸に寄港した後、西の林邑を経て扶南へ向かいます。')]
  ],
  luzon_landing:(c,d)=>[
   ['messenger',c.t('使節已抵達呂宋北岸。','使節がルソン北岸に着きました。')],
   ['clerk',d.can_build?c.t('此處可尋泊地。是否調兵築城，請主上裁決。','ここには船を泊められます。兵を送り、築城するかご決裁ください。'):c.t('船隊已確認港灣，將繼續南行。','船団は湾の様子を確かめ、さらに南へ向かいます。')]
  ],
  luzon_settlement_completed:c=>[
   ['messenger',c.t('城垣與泊地均已完工。','城壁と船着き場が完成しました。')],
   ['clerk',c.t('築城士兵已在呂宋列入預備兵名冊。','築城にあたった兵をルソンの予備兵名簿に記しました。')]
  ],
  historical_wei_invades_shu:c=>[
   ['subject',c.t('進取漢中，須先定各路的出發時日與補給。','漢中へ進むには、まず各軍の出発日と補給を定めねばならぬ。')],
   ['other',c.t('我軍另察武都方向，各部須依山路實況前進。','我が軍は武都方面を調べよう。各部隊は山道の状況に合わせて進め。')]
  ],
  city_founded:(c,d,ids)=>[['messenger',d.settlement
   ?c.t(`部隊自${c.city(d.parent)}渡海，已在${c.city(ids[0])}設城。`,`${c.city(d.parent)}から渡海した部隊が、${c.city(ids[0])}に築城しました。`)
   :c.t(`${c.place}的新城建置已完成。`,`${c.place}の新しい都市が開設されました。`)],['clerk',c.t('城中人員與資源已列冊，請核對後再定部署。','都市の人員と資源を記録しました。ご確認のうえ配置をご指示ください。')]],
  city_captured:c=>[['messenger',c.t(`${c.place}已易主，城內情勢呈上。`,`${c.place}の支配が変わりました。都市の状況をご報告します。`)],['clerk',c.t('請核對守軍與庫存，安排後續防務。','守備隊と在庫を確認し、次の守備を整えましょう。')]],
  city_upgraded:c=>[['clerk',c.t(`${c.place}的都市規模已擴大。`,`${c.place}の都市規模が拡大しました。`)],['messenger',c.t('已列出新規模的基準月產，實際月產可在都市情報查看。','新しい規模の基準月産を記しました。実際の月産は都市情報で確認できます。')]],
  city_renamed:c=>[['clerk',c.t('年代已至，這一地圖節點的顯示城名依設定切換。','年代の境界に達し、この地図拠点の表示名が設定どおり切り替わりました。')],['messenger',c.t('現有歸屬與駐軍照舊列冊，詳情請閱史實背景。','現在の支配と駐屯を引き継いで記録しました。史実との関係は下の説明をご覧ください。')]],
  battle_started:c=>[['subject',c.t('敵我已接戰，諸隊依地形布置。','敵味方が交戦した。各隊、地形を見て布陣せよ。')],['other',c.t('戰陣已開，且看各自的本領。','戦いは始まった。互いの力を試そう。')]],
  battle_result:c=>[['messenger',c.t('戰鬥已分結果，兵損與歸降名冊在此。','戦闘の結果が出ました。損失と降伏の記録はこちらです。')],['clerk',c.t('請依戰果安排留守與後續行動。','戦果に従い、守備と次の行動を整えましょう。')]],
  duel_started:c=>[['subject',c.t('可敢與我一決高下？','我と勝負する覚悟はあるか。')],['other',c.t('既已應戰，便以手中兵刃見分曉！','勝負は受けた。この得物で決着をつけよう！')]],
  duel_result:c=>[['messenger',c.t('兩將交鋒已止，結果已呈報。','両将の打ち合いが終わりました。結果をご報告します。')],['clerk',c.t('體力與去留請按本次結果核對。','体力と戦場への残留は、今回の結果をご確認ください。')]],
  tactic:(c,d)=>d.qimen_phase==='daily'?[['subject',c.t('陣勢仍在運轉，查報敵軍損失。','陣はなお働いている。敵軍の損失を報告せよ。')],['messenger',c.t('日界效果已結算，無須再次下令。','日界の効果は精算済みです。再度の命令は不要です。')]]:[['subject',c.t('照此計行事，諸隊配合！','この計に従え。各隊、呼応せよ！')],['messenger',d.success===false?c.t('此計未能奏效，請另擇良策。','この計は効果を上げませんでした。次の策をご検討ください。'):c.t('計略已施行，實際成效請察看戰陣。','計略を実行しました。実際の効果は戦場をご確認ください。')]],
  march_weather:c=>[['messenger',c.t('行軍途中遇險，請核對各隊損失。','行軍中に災害が起きました。各隊の損失をご確認ください。')],['subject',c.t('清點各隊，依現有兵糧與兵力再作進退。','各隊を点呼し、残る兵糧と兵力を見て進退を決めよう。')]],
  route_discovered:c=>[['messenger',c.t('探索船隊已抵達，這條航路可以記入地圖了。','探索の船隊が到着しました。この航路を地図に記せます。')],['clerk',c.t('新航路已列入，往後仍須按實際日數與風險行走。','航路を登録しました。今後も実際の日数と危険に従って航行します。')]],
  march_arrived:c=>[['subject',c.t(`已抵達${c.place}，請核對接收與駐防。`,`${c.place}に到着しました。受け入れと守備をご確認ください。`)],['clerk',c.t('人員與物資按抵達時的城池狀態辦理。','武将と物資は、到着時の都市の状態に従って扱います。')]],
  march_returned:c=>[['messenger',c.t('原行軍已折返或取消，現況呈上。','元の行軍は帰還または中止となりました。現状をご報告します。')],['clerk',c.t('請核對人員實際位置，勿按原抵達計畫調兵。','武将の実際の位置を確認し、元の到着予定に基づく配置を見直しましょう。')]],
  march_resupplied:c=>[['steward',c.t('兵糧已實際交付，隨軍補給已入帳。','兵糧の引き渡しを終え、携行分に記録しました。')],['messenger',c.t('請按補給後的存量安排前進或等候。','補給後の在庫に従い、前進か待機をご指示ください。')]],
  march_starvation:c=>[['messenger',c.t('軍中兵糧不足，已發生缺糧減員。','軍中の兵糧が不足し、飢餓による損耗が出ています。')],['steward',c.t('請安排途中補給，現有存量與損失均在下方。','途中補給をご手配ください。残量と損失は下に記しました。')]],
  march_retreat:c=>[['messenger',c.t('部隊補給或道路有變，撤退狀況呈上。','部隊の補給または経路に変化があり、撤退の状況をご報告します。')],['clerk',c.t('請按實際去向安排接應，返程仍須行走。','実際の行き先に合わせて受け入れをご手配ください。帰還にも移動が必要です。')]],
  new_year:c=>[['clerk',c.t('歲序更新，人物年代與各城收支已核對。','年が改まり、武将の年代と各都市の収支を確認しました。')],['messenger',c.t('請察看新的名冊與疆界，再定今年方略。','新しい名簿と支配域を確かめ、本年の方針をご指示ください。')]],
  campaign_victory:c=>[['messenger',c.t('天下諸城已歸一統！','天下の諸都市が一つにまとまりました！')],['clerk',c.t('戰役結果已列冊，可保存這次進程。','戦役の結果を記録しました。この進行状況を保存できます。')]],
  campaign_defeat:c=>[['messenger',c.t('本方已無法繼續這場戰役。','我が勢力は、この戦役を続けられなくなりました。')],['clerk',c.t('結果仍可保存，亦可另選劇本再起。','結果は保存できます。別のシナリオで再び始めることもできます。')]],
  ai_campaign:c=>[['messenger',c.t('敵軍已擬定以我方城池為目標的進軍計畫，預定來源與會合期呈上。','敵軍が我らの都市を目標とする進軍計画を立てました。予定の出発地と合流時期をご報告します。')],['clerk',c.t('計畫不代表各隊均已出發；請核對在途部隊，預備守軍與補給。','計画の作成だけでは全隊の出発を意味しません。行軍中の部隊を確認し、守備と補給を整えましょう。')]],
  equipment_acquired:c=>[['target',c.t('此件武具已收入本人裝備，當善加運用。','この武具を自らの装備に収めました。使いこなしてみせましょう。')],['steward',c.t('持有人與取得方式已記明，並無重複添置。','所持者と入手方法を記しました。重複して追加していません。')]],
  city_developed:c=>[['actor',c.t('所命開發已完成，土地、產業或人口的成果呈上。','ご指示の開発を終えました。土地・産業または人口の成果をご報告します。')],['clerk',c.t('資金與統治度已按實際成果記帳。','実際の成果に従い、資金と統治度を記録しました。')]],
  officer_unrest:(c,d)=>[
   ['messenger',c.t(`${c.place}傳來急報，事關${c.subject.name}所部。`,`${c.place}から急報です。${c.subject.name}の部隊に関する知らせです。`)],
   ['clerk',d.outcome==='warning'?c.t('趁軍心未散，宜速查欠餉，遣人安撫。','まだ間に合います。俸給の滞納を調べ、人を遣わして慰撫しましょう。'):c.t('各營已回報，請查閱軍情。','各陣からの報告が届きました。軍情をご確認ください。')]],
  work_completed:c=>[
   ['messenger',c.t(`${c.place}工事告成，特來報竣。`,`${c.place}の工事が完了しました。`)],
   ['clerk',c.t('工料已核，民夫可歸。','資材を確認しました。人夫を帰します。')]],
  court_decision:c=>[
   ['messenger',c.t(`${c.place}傳來婚姻變動的消息。`,`${c.place}から婚姻に関する知らせが届きました。`)],
   ['clerk',c.t('名分之變已入簿，子女世系照舊。','身分の変更を記録しました。子の系譜は変わりません。')]],
  civil_unrest:c=>[['messenger',c.t(`${c.place}統治不穩，地方情況呈上。`,`${c.place}の統治が不安定になりました。地方の状況をご報告します。`)],['clerk',c.t('損失已據實列明，城池歸屬仍未改變。請安排開發安定地方。','実際の損失を記しました。都市の所属は変わっていません。開発を進め、地方を安定させましょう。')]],
  battle_supply_exhausted:(c,d)=>[['steward',c.t('隨軍兵糧已無法支應本日軍需。','携行兵糧では本日の軍需を賄えません。')],['messenger',d.side==='attackers'?c.t('攻方已因缺糧撤退，戰果已列明。','攻撃側は兵糧不足で撤退しました。戦果をご報告します。'):c.t('守方已因缺糧失守，攻方獲勝。','防御側は兵糧不足で陥落し、攻撃側が勝利しました。')]],
  town_developed:c=>[['actor',c.t('城町發展之事已辦妥，請查驗新設施。','町の発展を終えました。利用できる施設をご確認ください。')],['clerk',c.t('所需金錢已支付，新等級已入冊。','費用を支払い、新しい段階を記録しました。')]],
  officer_treated:c=>[['doctor',c.t('療治已畢，恢復情況請見下方。','治療を終えました。回復の結果は下をご覧ください。')],['target',c.t('有勞醫者，我會按目前體力安排軍務。','お世話になりました。今の体力に合わせて軍務にあたります。')]],
  officer_studied:c=>[['teacher',c.t('此次修學已畢，所學當用於實務。','今回の学びを終えました。得た知識を実務にお役立てください。')],['target',c.t('謹記教誨，願以所學報效。','教えを胸に、学んだことを役立てましょう。')]],
  grain_traded:(c,d)=>[['actor',d.destination==='battle'?c.t('已購兵糧直接補入本方隨軍糧隊。','購入した兵糧を、自軍の携行分へ直接補給しました。'):c.t('依此次報價完成兵糧交易。','今回の相場に従い、兵糧の取引を終えました。')],['merchant',c.t('資金與兵糧當面交割，數目在下方，請查點。','代金と兵糧を引き渡しました。下の数量をお確かめください。')]],
  equipment_bought:c=>[['merchant',c.t('所購武具已交付，請查驗。','お買い上げの武具をお渡しします。お確かめください。')],['target',c.t('武具已收妥，當依其長處運用。','確かに受け取りました。この武具の長所を活かしましょう。')]],
  prevention_improved:c=>[['actor',c.t('已完成本次防災整備與修繕。','今回の防災整備と修繕を終えました。')],['clerk',c.t('費用與整備成果已列明，請察看城況。','費用と整備の結果を記しました。都市の状態をご確認ください。')]],
  regional_disaster:(c,d)=>{
   const reports={
    dust:['風捲黃沙，田間幼苗被砂土掩埋。','砂塵が舞い上がり、畑の苗が砂に埋もれました。'],
    typhoon:['沿海風雨大作，成片莊稼倒伏。','海沿いで暴風雨が吹き荒れ、作物がなぎ倒されました。'],
    locust:['飛蝗成群落下，轉眼只剩光稈。','イナゴの群れが降り立ち、たちまち茎だけが残りました。'],
    cold:['一夜驟寒，田裡的麥葉已經凍傷。','一夜にして冷え込み、麦の葉が凍りつきました。'],
    hail:['冰雹打穿了葉片，田埂上盡是斷莖。','雹が葉を貫き、折れた茎が畦に散らばっています。'],
    snow:['積雪壓倒了麥苗，農人正搶救田畝。','大雪で麦の苗が倒れ、農民が雪を取り除いています。'],
    frost:['晨霜未退，嫩芽已經發黑。','朝霜が消えぬうちに、若芽が黒ずみました。']
   };
   return [['messenger',c.t(...(reports[d.hazard]||['各郡急報。','各郡からの急報です。']))],
    ['clerk',c.t('各城災情已標在圖上。月結時少收新糧，官倉存糧照舊。','各地の被害を地図に記しました。月替わりの収穫は減りますが、備蓄は無事です。')]];
  },
  disaster_chronicle:(c,d)=>{
   const reports={
    sanfu:['三輔久旱，田間的麥苗已經枯黃。','三輔では雨が降らず、麦が枯れ始めています。'],
    swarm:['蝗群越過田埂，所過之處，禾穗所剩無幾。','イナゴの群れが田畑を越え、穂を食い尽くしています。'],
    famine:['市上穀價又漲了，許多人已買不起一斗米。','市の穀価がまた上がり、一斗の米も買えない者が増えています。'],
    chibi:['江上傳來軍報，曹軍營中疫病流行。','川沿いからの軍報です。曹操軍の陣中で疫病が広がっています。'],
    jianan:['北方多郡報疫，尋常百姓與士人皆未能倖免。','北方の各郡から疫病の報せです。民にも文人にも被害が出ています。'],
    luoyang:['洛陽城內疫病大作，醫者日夜奔走。','洛陽で疫病が流行し、医師が昼夜を問わず駆け回っています。']
   };
   const message=reports[d.episode]||['各郡急報已到，請過目。','各地から急報です。ご覧ください。'];
   return [['messenger',c.t(...message)],
    ['clerk',d.crop?c.t('請核對官倉存糧，再定本月糧秣。','備蓄を確かめ、今月の兵糧をお決めください。'):c.t('各地受疫情影響的情況已標在圖上。','疫病の影響を地図に記しました。')]];
  },
  quake_damage:(c,d)=>[
   ['messenger',d.causes?.includes('drained')?c.t('河水已退，河道重通。','水が引き、川が通れるようになりました。'):c.t('各處已清點災情，這是最新的回報。','被災地の調査を終えました。最新の報告です。')],
   ['clerk',d.timers?.lake||d.timers?.port?c.t('水路受阻，請查閱路網。','水路が塞がれています。経路をご確認ください。'):c.t('城政可安置災民、修復民居和城牆。','内政で避難民を救済し、家屋と城壁を復旧できます。')]
  ],
  earthquake:(c,d)=>d.aftershock?[
   ['messenger',d.losses.some(l=>l.extra_damage)?c.t('餘震又至，尚未修好的民居再受重創。','余震です。未復旧の家屋に追加被害が出ました。'):c.t('先前地動之處又傳來餘震。','先日の地震に続いて余震がありました。')],
   ['clerk',d.roads?c.t('道路受阻，請按圖上的紅叉查明復通日期。','道が寸断されました。地図の赤い印で復旧日をご確認ください。'):c.t('本次未添斷路，請查看各城災情。','新たな通行止めはありません。各都市の被害をご確認ください。')]
  ]:[
   ['messenger',d.recovery?.some(r=>r[2]>0)?c.t('民居震毀，請在下旬遷徙前開倉賑濟，或派人重建。','家屋が倒壊しました。次の旬に住民が移る前に、救済または復興をご指示ください。'):d.losses?.some(l=>l.damage_added||l.grain_loss||l.population_loss)?c.t('城中傳來震災損失，請查點倉糧，派員修繕。','被災した都市から報告です。兵糧を確認し、修繕を命じてください。'):c.t('各地傳來地動的消息，震情已報到。','地揺れの知らせが届きました。')],
   ['clerk',d.roads?c.t('已有道路受阻，請從圖上的紅叉查明去路。','道が塞がれました。地図の赤い印から迂回路をご確認ください。'):c.t('這次未添斷路，展開「路網」便可找到震中。','新たな通行止めはありません。「経路」から震央を確認できます。')]
  ],
  road_interrupted:c=>[
   ['messenger',c.t('急報！地震毀了道路，車馬不得通行。','急報です！地震で道が崩れ、車馬が通れません。')],
   ['clerk',c.t('我已在圖上標出斷處，請看還能從何處繞行。','寸断した区間を地図に記しました。迂回できる道をご確認ください。')]
  ],
  road_restored:c=>[
   ['messenger',c.t('修路的民夫捎來消息，震壞的路段已經修通。','道を直していた人々から、復旧の知らせが届きました。')],
   ['clerk',c.t('我這就撤下標記，出發前還得查清沿途路況。','地図の印を外します。出発の前に道中の状況も確かめましょう。')]
  ],
  city_disaster:c=>[['messenger',c.t(`${c.place}遇災，損失數目在此。`,`${c.place}で災害が起きました。損失の記録はこちらです。`)],['clerk',c.t('按實際防災與庫存結算，請安排後續修整。','実際の防災と在庫に従い処理しました。今後の修繕をご手配ください。')]],
  city_harvest:c=>[['messenger',c.t('今年未受災的都市迎來九月豐收。','今年、災害のなかった都市で九月の収穫が増えました。')],['clerk',c.t('各城增收的糧已入庫。','増収分の糧は各都市の倉に納めました。')]],
  treasure_found:c=>[['actor',c.t('此次尋訪有所得，已尋得寶物。','今回の探索で、宝を見つけました。')],['steward',c.t('寶物已入庫，搜尋費用亦已入帳。','宝を倉庫に収め、探索費用も記帳しました。')]],
  treasure_search_failed:c=>[['actor',c.t('四處尋訪，此番尚未尋得寶物。','各所を探しましたが、今回は宝を見つけられませんでした。')],['steward',c.t('搜尋費用已記錄，庫中未另添寶物。','探索費用を記録しました。倉庫の宝は増えていません。')]],
  treasure_sold:c=>[['actor',c.t('已依此次數量售出庫中寶物。','今回の指定数量に従い、倉庫の宝を売却しました。')],['merchant',c.t('寶物收妥，價金已交付，請查點。','宝を受け取り、代金をお渡ししました。お確かめください。')]],
  officer_rewarded:c=>[['actor',c.t('此份賞賜，願卿繼續盡力。','この褒美を受け取り、今後も力を尽くしてほしい。')],['target',c.t('承蒙厚賜，謹領此意。','ありがたき褒美、そのお心を受け止めます。')]],
  governor_assigned:c=>[['clerk',c.t('太守任用方式已登記。','太守の任用方法を登録しました。')],['governor',c.t('當按目前任用安排，照管城中事務。','現在の任用に従い、都市の務めを担当します。')]],
  staff_candidate:c=>[['staff',c.t('願在此城任事，請予考察。','この都市で働きたく存じます。ご検討ください。')],['clerk',c.t('已列為候選，是否雇用仍待確認。','候補として記しました。採用には確認が必要です。')]],
  staff_hired:c=>[['clerk',c.t('雇用手續已妥，職事與俸給照名冊辦理。','採用の手続きを終えました。務めと俸給は名簿に従います。')],['staff',c.t('承蒙錄用，願盡力任事。','採用いただき、力を尽くして働きます。')]],
  staff_declined:c=>[['clerk',c.t('此次未能錄用，還請見諒。','このたびは採用を見送ります。ご了承ください。')],['staff',c.t('既如此，我便另尋去處。','承知しました。別の勤め先を探しましょう。')]],
  staff_expired:c=>[['messenger',c.t('這位文吏的候選資格已撤回。','この文官の候補資格が取り下げられました。')],['clerk',c.t('未另行雇用或扣款，撤回原因已記明。','別途の採用や支払いはなく、理由を記録しました。')]],
  staff_salary:c=>[['clerk',c.t('本月文吏俸給與工作成果已列明。','今月の文官の俸給と業務成果をまとめました。')],['steward',c.t('應付與實付金額均有記錄，請察看欠薪情況。','支払予定額と実額を記録しました。未払いの状況をご確認ください。')]],
  staff_allegiance:c=>[['messenger',c.t('城池所屬已有變動，留任名冊呈上。','都市の所属が変わりました。留任者の名簿をお届けします。')],['staff',c.t('我仍留在本城，照目前歸屬辦理地方事務。','この都市に留まり、現在の所属に従って地方の務めを続けます。')]],
  child_birth:c=>[['messenger',c.t('府中傳來添丁的喜訊。','お子の誕生を知らせる吉報が届きました。')],['clerk',c.t('已將父母和孩子的姓名記入家譜。','ご両親とお子の名を家系図に記しました。')]],
  domestic_report:c=>[['clerk',c.t('所委內政已結算，本次收支與成果呈上。','担当の内政を処理しました。今回の収支と成果をご報告します。')],['steward',c.t('帳冊已按實際支出與入庫核對。','実際の支出と入庫に照らし、帳簿を確認しました。')]],
  transport_departed:c=>[['steward',c.t('貨物已點清，運輸隊正式出發。','荷の点検を終え、輸送隊が出発しました。')],['messenger',c.t('途中仍須行走，抵達或交付後再報成果。','経路を進み、到着または引き渡し後に結果をご報告します。')]],
  transport_arrived:c=>[['messenger',c.t('運輸隊已抵達，請接收現存貨物。','輸送隊が到着しました。残る荷をお受け取りください。')],['steward',c.t('已按實際貨物完成交付。','実際の荷を確認し、引き渡しを終えました。')]],
  transport_returned:c=>[['messenger',c.t('運輸任務或返程狀態已有變化。','輸送任務または帰路の状況が変わりました。')],['steward',c.t('貨物按實際位置保管，請核對本次去向。','荷は実際の所在地で保管します。今回の行き先をご確認ください。')]],
  transport_weather:c=>[['messenger',c.t('運輸途中遇險，請核對人員與貨物損失。','輸送中に災害に遭いました。人員と荷の損失をご確認ください。')],['steward',c.t('現存貨物已點清，損失不重複記帳。','残る荷を確認しました。同じ損失を重ねて計上しません。')]]
 };
 function event(row,view,language='zh-Hant',i18n){
  if(!row||!Object.hasOwn(EVENTS,row.kind))return [];
  const c=context(view,language,i18n),d=row.details||{},ids=row.person_ids||[];
  const subjectId=row.kind==='faction_coup'?ids.at(-1):ids[0]??(row.kind==='campaign_start'?view?.game?.extension?.leaders?.[row.factions?.[0]||view?.game?.player]:null);
  const subject=c.person(subjectId),actor=c.person(d.actor),target=c.person(d.target||ids[0]),other=c.person(ids[1]);
  const speakers={subject,actor,target,other,governor:d.governor?c.person(d.governor):c.role('clerk'),staff:c.person(d.staff_id,'clerk',d),...Object.fromEntries(Object.keys(ROLES).map(key=>[key,c.role(key)]))};
  Object.assign(c,{subject,place:(row.city_ids||[]).map(c.city).join(' → ')||c.t('戰役各地','各地')});
  return EVENTS[row.kind](c,d,row.city_ids||[],row).map(([who,text])=>({...speakers[who],text}));
 }
 // Council orders refresh their own panel and ledger after confirmation.
 const COMMANDS=Object.freeze({strategy:'silent',new:'event',persuade_officer:'event',recruit_officer:'event',three_visits:'event',southern_mission:'silent',transfer:'inline',tactic:'inline',duel_start:'inline',duel_action:'inline',allocate:'inline',allocation_close:'silent',recruit:'inline',depart:'inline',attack:'inline',battle_move:'inline',battle_place:'silent',battle_quick:'silent',battle_wait:'inline',battle_facility:'inline',battle_reinforce:'silent',battle_decline_support:'silent',retreat:'inline',settle:'event',end_turn:'inline',ai:'silent',arrivals:'silent',observe_turn:'silent',observer_control:'silent',siege_form:'inline',siege_orders:'inline',siege_step:'inline',siege_withdraw:'inline',hire_staff:'event',manage_staff:'silent',refresh_staff:'event',reject_staff:'event',dismiss_staff:'silent',rehire_staff:'silent',staff_recruit:'event',choose_successor:'event',history_choice:'event',diplomacy:'event',set_domestic:'inline',set_logistics:'inline',dispatch_transport:'event',dispatch_road_relief:'silent',road_safety_exit:'silent',field_response:'silent',search_treasure:'event',reward_officer:'event',sell_treasure:'event',set_governor:'event',set_treasury_policy:'inline',develop_land:'event',develop_industry:'event',develop_population:'event',epidemic_response:'inline',disaster_batch:'inline',relieve_city:'inline',rebuild_city:'inline',expand_granary:'inline',develop_town:'event',treat_officer:'event',study_officer:'event',trade_grain:'event',regional_market_order:'event',strategic_granary_order:'silent',grain_policy:'silent',transshipment_order:'silent',infrastructure_order:'silent',buy_equipment:'event',improve_prevention:'event',set_facility_policy:'inline',equip_owned:'event'});
 const ACTION_NAMES={strategy:['軍議','軍議'],history_choice:['歷史抉擇','歴史の岐路'],new:['開始戰役','戦役開始'],persuade_officer:['勸降','引き抜き'],recruit_officer:['登用','登用'],transfer:['調動','移動'],tactic:['施放計略','計略の使用'],duel_start:['挑戰單挑','一騎討ちの挑戦'],duel_action:['單挑行動','一騎討ちの行動'],allocate:['編兵','兵の編制'],recruit:['徵募預備兵','予備兵の募兵'],depart:['出征','出陣'],attack:['攻擊','攻撃'],battle_move:['戰術移動','戦術移動'],battle_place:['布陣確認','配置の確定'],battle_quick:['委任本戰','戦闘を委任'],battle_wait:['結束本方行動','自軍の行動終了'],battle_facility:['使用戰場設施','戦場施設の利用'],retreat:['撤退','撤退'],settle:['戰果結算','戦果の精算'],end_turn:['結束本旬','今旬の終了'],siege_form:['選擇陣形','陣形の選択'],siege_orders:['下達交鋒命令','交戦命令の指定'],siege_step:['推進交鋒','交戦の進行'],siege_withdraw:['退出交鋒','交戦からの離脱'],hire_staff:['雇用文吏','文官の採用'],manage_staff:['管理候選','候補の管理'],refresh_staff:['刷新候選','候補の入替'],reject_staff:['婉拒文吏','文官の採用見送り'],dismiss_staff:['辭退文吏','文吏の解任'],rehire_staff:['復聘文吏','文吏の再雇用'],staff_recruit:['文吏尋訪','文官による登用'],choose_successor:['選擇繼承者','後継者の選択'],three_visits:['拜訪諸葛亮','諸葛亮を訪ねる'],southern_mission:['呂宋築城計畫','ルソンの築城計画'],set_domestic:['內政委任','内政の担当'],set_logistics:['運輸方針','輸送の方針'],dispatch_transport:['派出運輸隊','輸送隊の派遣'],search_treasure:['尋寶','宝の探索'],reward_officer:['賞賜','褒美'],sell_treasure:['出售寶物','宝の売却'],set_governor:['任命太守','太守の任命'],set_treasury_policy:['寶庫方針','宝庫の方針'],develop_land:['開墾土地','土地の開墾'],develop_industry:['發展產業','産業の開発'],develop_population:['開發城町人口','町の人口開発'],epidemic_response:['防疫','防疫'],disaster_batch:['批量救災','救災の一括実行'],relieve_city:['開倉賑濟','避難民の救済'],rebuild_city:['災後重建','震災復興'],expand_granary:['擴建糧倉','穀倉の増築'],develop_town:['發展城町','町の発展'],treat_officer:['療傷','治療'],study_officer:['修學','学習'],trade_grain:['交易兵糧','兵糧の取引'],regional_market_order:['區域市場訂單','地域市場の注文'],strategic_granary_order:['戰略調糧','戦略備蓄の操作'],grain_policy:['官倉輪換','穀物の循環保管'],buy_equipment:['購買武具','武具の購入'],improve_prevention:['防災整備','防災整備'],set_facility_policy:['設施方針','施設の方針'],equip_owned:['裝備備用武具','予備武具の装備']};
 function freshEvents(before,after){const floor=before?.game?.extension?.events?.next_id||1;return (after?.game?.extension?.events?.items||[]).filter(row=>row.id>=floor);}
 function command(kind,payload={},before,after,{language='zh-Hant',i18n,error=null}={}){
  if(!Object.hasOwn(COMMANDS,kind))return [];
  const c=context(after||before,language,i18n),prior=context(before,language,i18n),action=pick(language,...(ACTION_NAMES[kind]||['操作','操作']));
  const duel=kind==='duel_action'?before?.game?.battle?.extended?.duel:null,encounter=kind.startsWith('siege_')?before?.game?.battle?.extended?.siege:null;
  const actor=prior.person(payload.actor??payload.officer??payload.officers?.[0]??duel?.actor??encounter?.actor),target=prior.person(payload.target??duel?.target??encounter?.target),leader=prior.person(before?.game?.extension?.leaders?.[before?.game?.player],'ruler');
  const line=(speaker,text)=>({...speaker,text}),reply=text=>[line(leader,c.t(`${action}之事，請照此辦理。`,`${action}を、この指定で進めてほしい。`)),line(actor,text)];
  if(error)return [line(actor,c.t(`請示${action}。`,`${action}を願い出ます。`)),line(c.role('clerk'),c.t(`此次未能執行：${c.tr(error)}`,`今回は実行できません：${c.tr(error)}`))];
  if(COMMANDS[kind]==='silent'||COMMANDS[kind]==='event')return [];
  if(kind==='epidemic_response'){
   const status=after?.catalog?.map_epidemics?.cities?.[payload.city];
   if(status?.[payload.action]===3)return reply(payload.action==='care'?
    c.t('已設醫救治，未來三旬可減輕疫損。','救護を手配しました。次の三旬の被害を軽減します。'):
    c.t('已下令隔離，未來三旬暫停流民出入。','隔離を命じました。次の三旬は避難民の往来を止めます。'));
   return reply(c.t('可於人口圖查閱本城疫情。','都市の状況は人口図で確認できます。'));
  }
  if(kind==='disaster_batch'){
   const count=payload.ids?.length??0;
   return reply(c.t(`已辦妥 ${count} 項救災提案。`,`救災の提案を ${count} 件実行しました。`));
  }
  if(kind==='relieve_city'||kind==='rebuild_city'){
   const change=before?.catalog?.facilities?.cities?.[payload.city]?.recovery;
   if(kind==='relieve_city'&&change?.grain&&change.relief_quotes){
    const paid=before.game?.cities?.[payload.city]?.gold-after?.game?.cities?.[payload.city]?.gold;
    if(Number.isSafeInteger(paid)&&paid>0)return reply(c.t(`已支出 ${paid} 金、發糧 ${change.grain}，在本城安置 ${change.grain} 人。`,`資金 ${paid} と兵糧 ${change.grain} を使い、${change.grain} 人を市内で受け入れました。`));
   }
   if(kind==='relieve_city'&&change?.grain)return reply(c.t(`已發糧 ${change.grain}，在本城安置 ${change.grain} 人。`,`兵糧 ${change.grain} を支給し、${change.grain} 人を市内で受け入れました。`));
   if(kind==='rebuild_city'&&change?.repair)return reply(c.t(`已修復 ${change.repair} 點震損。`,`震災による被害を ${change.repair} 回復しました。`));
   return reply(c.t('已核對重建和安置記錄。','復興と受け入れの記録を確認しました。'));
  }
  if(kind==='expand_granary'){
   const granary=after?.catalog?.facilities?.cities?.[payload.city]?.granary,limit=granary?.capacity;
   if(payload.work&&granary?.safety){
    const s=granary.safety;
    return [line(actor,payload.work==='repair'?c.t('官倉已修繕。','官倉を修繕しました。'):c.t('官倉已加固。','官倉を補強しました。')),
     line(c.role('clerk'),c.t(`耐久 ${s.durability}，加固 ${s.fort} 級，可存糧 ${limit}。`,`耐久 ${s.durability}、補強 ${s.fort} 段階、容量 ${limit}。`))];
   }
   return [line(actor,c.t('糧倉已完工。','穀倉の工事が終わりました。')),line(c.role('clerk'),Number.isSafeInteger(limit)?c.t(`如今官倉可存糧 ${limit}。`,`これで官倉に兵糧を ${limit} まで収められます。`):c.t('已核對官倉容量。','官倉の容量を確認しました。'))];
  }
  const receipt=after?.presentation,scenes=receipt?.revision===after?.revision&&Array.isArray(receipt.scenes)?receipt.scenes:[];
  const scene=typeof GameBattleView==='undefined'?scenes.find(row=>row.kind===({tactic:'tactic',duel_start:'duel_start',duel_action:'duel_action',attack:'attack',battle_move:'move'}[kind])&&String(row.actor)===String(payload.actor))||null:GameBattleView.resultScene(kind,payload,before,after);
  if(kind==='duel_start'){
   const refused=scene?.success===false,accepted=scene?.success===true||!!after?.game?.battle?.extended?.duel;
   return [line(actor,c.t('可敢與我一決高下？','我と勝負する覚悟はあるか。')),line(target,refused?c.t('今日不與你爭這匹夫之勇。','今はその勝負に付き合うつもりはない。'):accepted?c.t('既然相邀，便來一戰！','その勝負、受けて立とう！'):c.t('此次挑戰已處理，請察看戰場現況。','今回の挑戦を処理しました。戦場の現状をご確認ください。'))];
  }
  if(kind==='tactic'){
   const row=freshEvents(before,after).find(e=>e.kind==='tactic'&&e.details?.actor===actor.personId)||freshEvents(before,after).find(e=>e.kind==='tactic');
   const success=scene?scene.success:row?.details?.success;
   return [line(actor,c.t('依此計行事，諸隊配合！','この計に従え。各隊、呼応せよ！')),line(c.role('messenger'),success===false?c.t('此計未能奏效，請另擇良策。','この計は効果を上げませんでした。次の策をご検討ください。'):c.t('計略已執行，實際成效請察看戰場。','計略を実行しました。実際の効果は戦場をご確認ください。'))];
  }
  if(kind==='attack')return [line(actor,c.t('向敵軍進擊！','敵へ攻めかかれ！')),line(c.role('messenger'),c.t('接戰已處理，傷亡與位置請見戰場。','交戦を処理しました。損害と位置は戦場をご確認ください。'))];
  if(kind==='battle_move')return [line(actor,c.t('各隊隨我轉進，留意地勢。','各隊、我に続け。地形に気を配れ。')),line(c.role('messenger'),c.t('移動已處理，現有位置與機動力已更新。','移動を処理しました。現在地と機動力を更新しています。'))];
  if(kind==='duel_action'){
   const moves={strike:['接我一擊！','この一撃を受けよ！'],guard:['穩住架勢，先守住此招。','構えを保ち、この一手を防ごう。'],feint:['且試探對手的破綻。','相手の隙を探ってみよう。'],desperate:['全力一搏！','全力で勝負する！'],withdraw:['收住兵刃，尋機退下。','得物を引き、退く機を探ろう。']};
   return [line(actor,c.t(...(moves[payload.move]||['依所選招式應對。','選んだ技で応じよう。']))),line(c.role('messenger'),c.t('本合交鋒已處理，體力與勝負請見戰場。','この打ち合いを処理しました。体力と勝敗は戦場をご確認ください。'))];
  }
  if(kind==='battle_wait')return [line(c.role('officer'),c.t('本方暫止行動，各隊戒備。','自軍の行動を終える。各隊、警戒せよ。')),line(c.role('messenger'),c.t('已處理換方，請留意敵軍動向。','手番の交代を処理しました。敵の動きにご注意ください。'))];
  if(kind==='depart'||kind==='transfer'){
   const previous=new Set((before?.game?.extension?.travel?.marches||[]).map(row=>row.id)),march=(after?.game?.extension?.travel?.marches||[]).find(row=>!previous.has(row.id)&&row.source===payload.source&&row.target===payload.target);
   return [line(leader,c.t(`率所選諸將前往${c.city(payload.target)}。`,`選んだ諸将を率い、${c.city(payload.target)}へ向かえ。`)),line(actor,march?c.t('已奉命出發，按所選路線行軍；抵達時再報。','出発しました。選択した経路を進み、到着時にご報告します。'):c.t('命令已執行，請按目前部隊狀態調度。','命令を実行しました。現在の部隊状況に従ってご指示ください。'))];
  }
  if(kind==='recruit'){
   const id=payload.city,a=before?.game?.cities?.[id]?.reserves,b=after?.game?.cities?.[id]?.reserves;
   return reply(Number.isSafeInteger(a)&&Number.isSafeInteger(b)?c.t(`徵募已辦妥，本城預備兵由${a}增為${b}。`,`募兵を終えました。この都市の予備兵は${a}から${b}になりました。`):c.t('徵募已辦妥，名冊已更新。','募兵を終え、名簿を更新しました。'));
  }
  if(kind==='allocate'){
   const rows=Array.isArray(payload.allocations)?payload.allocations:[{officer:payload.officer}],changed=rows.filter(row=>before?.game?.officers?.[String(row.officer)]?.troops!==after?.game?.officers?.[String(row.officer)]?.troops).length;
   return reply(changed?c.t(`已按確認名單完成${changed}名武將的編兵。`,`確定した名簿に従い、${changed}名の武将の兵を編制しました。`):c.t('編兵數目未變，仍按目前名冊。','兵数に変更はありません。現在の名簿のままです。'));
  }
  if(kind.startsWith('set_'))return [line(leader,c.t('依此次選定的分工與方針辦理。','今回選んだ担当と方針に従って進めよ。')),line(c.role('clerk'),c.t(`${action}已登記，日後按實際條件執行。`,`${action}を登録しました。以後、実際の条件に従って実行します。`))];
  if(kind==='end_turn')return [line(leader,c.t('本旬部署既定，諸部依令行事。','今旬の配置は定まった。各部、命に従え。')),line(c.role('clerk'),c.t('本旬已交付處理，後續動向仍按實際進程。','今旬の処理へ進めました。以後の動きは実際の進行に従います。'))];
  if(kind==='battle_facility')return [line(actor,c.t('請依此次選項辦理。','今回の指定でお願いしたい。')),line(c.role(payload.action==='treat'?'doctor':'merchant'),c.t('手續已辦妥，費用與成效請見目前戰場。','手続きを終えました。費用と結果は現在の戦場をご確認ください。'))];
  if(kind==='retreat'||kind==='siege_withdraw')return [line(actor,c.t('諸隊收攏，依令退下。','各隊、まとまって退け。')),line(c.role('messenger'),c.t('撤退命令已執行，請察看目前戰況。','撤退の命令を実行しました。現在の戦況をご確認ください。'))];
  const replies={siege_form:['陣形已確定，請下達各隊命令。','陣形を確定しました。各隊の命令をご指定ください。'],siege_orders:['各隊命令已記錄，待推進交鋒。','各隊の命令を記録しました。交戦の進行をお待ちします。'],siege_step:['本巡交鋒已處理，請依現況再定進退。','この巡の交戦を処理しました。現状に合わせて進退をご指示ください。']};
  return reply(pick(language,...replies[kind]));
 }
 function relation(view,id,language='zh-Hant'){
  const row=view?.catalog?.officer_relations?.officers?.[String(id)];
  if(!row||typeof row.reason?.[language==='ja'?'ja':'zh']!=='string')return '';
  const reason=row.reason[language==='ja'?'ja':'zh'],loyalty=view?.game?.officers?.[String(id)]?.loyalty;
  const basis=row.blocked?pick(language,'；此為例外關係，不套用親緣或信任的任用忠誠基準','。例外関係のため、親族・信頼による任用時の忠誠基準は適用しません'):Number.isSafeInteger(row.floor)?pick(language,`；任用忠誠基準${row.floor}`,`。任用時の忠誠基準${row.floor}`):'';
  const current=Number.isSafeInteger(loyalty)?pick(language,`；目前忠誠${loyalty}`,`。現在の忠誠${loyalty}`):'';
  const lower=!row.blocked&&Number.isSafeInteger(loyalty)&&Number.isSafeInteger(row.floor)&&loyalty<row.floor?pick(language,'。目前數值低於基準，顯示依據不會改寫既有進度','。現在値は基準を下回ります。この説明の表示で既存の進行状況は書き換えません'):'';
  return pick(language,`與目前君主的關係依據：${reason}${basis}${current}${lower}。`,`現在の君主との関係の根拠：${reason}${basis}${current}${lower}。`);
 }
 function guidance(kind,payload,view,language='zh-Hant',i18n){
  if(!['recruit_officer','persuade_officer'].includes(kind))return [];
  const c=context(view,language,i18n),actor=c.person(payload.actor),target=c.person(payload.officer);
  return [{...actor,text:kind==='persuade_officer'?c.t('此番前往勸說，對方是否轉屬須待本人答覆。','引き抜きの説得に向かいます。移籍の意思は本人の返答を待ちます。'):c.t('此番尋訪，願請此人出仕；尚未提交前不作結果。','この人物を訪ね、仕官を願います。確定するまでは結果は決まりません。')},{...target,text:c.t('是否應允，待正式相詢後再答。','お受けするかは、正式なお話を伺ってからお答えします。')}];
 }
 function html(lines,{language='zh-Hant',portraits=root.GamePortraits,compact=false}={}){
  if(!Array.isArray(lines)||!lines.length)return '';
  return `<div class="dialogue-exchange${compact?' dialogue-compact':''}" data-dialogue-exchange data-l10n-native="${language==='ja'?'ja':'zh-Hant'}">${lines.map(line=>{
   const role=Object.hasOwn(ROLES,line.role)?line.role:'officer';
   const face=line.portrait&&portraits?.civilHtml?portraits.civilHtml(line.portrait,line.name,{locale:language}):
    line.personId&&portraits?.html?portraits.html(line.personId,line.name,{size:'battle'}):
    `<span class="dialogue-role" data-dialogue-role="${role}" aria-hidden="true"></span>`;
   return `<div class="dialogue-turn"${line.personId?` data-dialogue-person="${escape(line.personId)}"`:''}><div class="dialogue-face">${face}</div><div class="dialogue-words"><p class="dialogue-speaker">${escape(line.name)}</p><p>${escape(line.text)}</p></div></div>`;
  }).join('')}</div>`;
 }
 const api={event,command,guidance,relation,html,EVENT_KINDS:Object.freeze(Object.keys(EVENTS)),COMMANDS};
 if(typeof module==='object'&&module.exports)module.exports=api;else root.GameDialogue=api;
})(typeof window==='object'?window:globalThis);
