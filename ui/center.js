(() => {
  const view = document.getElementById('view-center');
  const tr = (ru,en) => _isEn() ? en : ru;
  const duration = seconds => formatDuration(seconds).replace('.',tr(',','.'));
  const esc = x => escapeHtml(String(x ?? ''));
  const $ = id => view.querySelector('#nc-'+id);
  const option = (value,text) => '<option value="'+esc(value)+'">'+esc(text)+'</option>';
  const button = (id,text) => '<button class="btn btn-glass" id="nc-'+id+'">'+esc(text)+'</button>';
  const card = (title,body) => '<article><h3>'+esc(title)+'</h3>'+body+'</article>';
  const row = (a,b) => '<div class="nc-row"><span>'+esc(a)+'</span><strong>'+esc(b)+'</strong></div>';
  const dom = (id,html) => {
    const target=$(id);
    target.innerHTML=html;
    if(id==='body') target.querySelectorAll('article').forEach((card,i)=>{
      card.style.setProperty('--delay',Math.min(i,4)*42+'ms');
    });
  };
  const active = () => view.classList.contains('active');
  let tab=0, iid='', peer='', generation=0, timer, audio;
  const item = id => state.instances.find(i=>i.id===id);
  const busy = id => state.runningInstances.includes(id)||state.launchingInstances.includes(id);
  const mode = () => {
    const home=document.getElementById('view-instances');
    let widget=document.getElementById('nc-home');
    if(state.settings?.nova_widgets){
      if(!widget){
        widget=document.createElement('button');
        widget.id='nc-home';
        widget.className='btn btn-glass';
        widget.style.marginBottom='12px';
        widget.onclick=()=>{tab=0;switchView('center');};
        home.querySelector('.view-header').after(widget);
      }
      widget.textContent=tr('В игре · ','Playtime · ')+duration(state.instances.reduce((sum,i)=>sum+(+i.play_seconds||0),0))+tr('   /   Центр управления →','   /   Control Center →');
    }else widget?.remove();
    document.body.classList.toggle('nc-eco', !!state.settings?.nova_eco && state.runningInstances.length>0);
    document.body.classList.toggle('nc-pointer', !!state.settings?.nova_cursor);
    if(state.settings?.nova_cursor){
      const color=getComputedStyle(document.documentElement).getPropertyValue('--accent').trim();
      const svg='<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"><path stroke="white" stroke-width="1.5" fill="'+color+'" d="M2 2L20 13L12 14L7 21Z"/></svg>';
      document.body.style.setProperty('--nc-pointer','url("data:image/svg+xml,'+encodeURIComponent(svg)+'") 2 2, pointer');
    }
    document.body.classList.toggle('nc-sky', !!state.settings?.nova_sky);
  };
  document.addEventListener('click',e=>{
    if (!state.settings?.nova_sound || !e.target.closest('button') || document.hidden) return;
    try {
      audio ||= new AudioContext();
      const tone=audio.createOscillator(), gain=audio.createGain(), now=audio.currentTime;
      tone.frequency.value=620;
      gain.gain.setValueAtTime(.016,now);
      gain.gain.exponentialRampToValueAtTime(.0001,now+.075);
      tone.connect(gain).connect(audio.destination);
      tone.start(); tone.stop(now+.08);
    } catch {}
  });
  function bind(id,fn) {
    const el=$(id);
    el.onclick=async()=>{
      el.disabled=true;
      try { await fn(); }
      catch(e) { showToast(String(e),'error'); }
      finally { el.disabled=false; }
    };
  }
  async function monitor() {
    if(!active()||document.hidden||!$('monitor')) return;
    try {
      const m=await api().center_monitor();
      if ($('monitor')) $('monitor').textContent='CPU '+(m.cpu??'…')+'% · '+m.threads+' '+tr('потоков','threads')+'   /   RAM '+((m.total-m.free)/1024).toLocaleString(tr('ru-RU','en-US'),{maximumFractionDigits:1})+' / '+Math.round(m.total/1024)+tr(' ГБ',' GB');
    } catch { if ($('monitor')) $('monitor').textContent='—'; }
  }
  function stats(rows) {
    const sorted=[...state.instances].sort((a,b)=>b.play_seconds-a.play_seconds);
    const total=sorted.reduce((v,i)=>v+(+i.play_seconds||0),0);
    const days=Array.from({length:7},(_,k)=>{const d=new Date();d.setDate(d.getDate()+k-6);return d;});
    const seconds=days.map(d=>rows.reduce((n,r)=>n+(new Date(r.end*1000).toDateString()===d.toDateString()?r.seconds:0),0));
    const peak=Math.max(1,...seconds);
    const chart=days.map((d,k)=>'<div><small>'+duration(seconds[k])+'</small><i style="height:'+Math.max(3,90*seconds[k]/peak)+'px"></i>'+d.toLocaleDateString(_isEn()?'en':'ru',{weekday:'short'})+'</div>').join('');
    const versions=new Map();
    sorted.forEach(i=>versions.set(i.mc_version,(versions.get(i.mc_version)||0)+(+i.play_seconds||0)));
    const fav=[...versions].sort((a,b)=>b[1]-a[1])[0];
    const goals=[1,10,100].map(t=>'<span class="nc-goal '+(total>=t*3600?'earned':'')+'">'+(total>=t*3600?'★ ':'☆ ')+t+tr(' ч',' h')+'</span>').join('');
    return '<div class="nc-grid">'+card(tr('Активность · 7 дней','Activity · 7 days'),'<div class="nc-chart">'+chart+'</div><small>'+tr('По дате завершения игры','New sessions by end date')+'</small>')+
      card(tr('За всё время','All time'),'<div class="nc-time">'+duration(total)+'</div>'+row(tr('Любимая версия','Top version'),total?fav[0]:'—')+'<div class="nc-tools">'+goals+'</div>')+'</div>'+
      card(tr('Сборки','Instances'),sorted.map(i=>row(i.name,duration(i.play_seconds))).join('')||tr('Здесь появятся твои сборки','Your instances will appear here'))+
      card(tr('Последние сессии','Recent sessions'),rows.slice(-15).reverse().map(r=>row((item(r.id)?.name||r.id)+' · '+new Date(r.end*1000).toLocaleString(tr('ru-RU','en-US'),{dateStyle:'short',timeStyle:'short'}),duration(r.seconds)+(r.code&&!r.stopped?tr(' · код выхода ',' · exit ')+r.code:''))).join('')||'<p>'+tr('История появится после первой игры','Play a session to see your history')+'</p>');
  }
  async function render(){
    const token=++generation;
    const current=()=>active()&&token===generation;
    const items=state.instances;
    if(!item(iid)) iid=items[0]?.id||'';
    if(!item(peer)||peer===iid) peer=items.find(i=>i.id!==iid)?.id||'';
    const inst=item(iid), id=iid, other=peer;
    const tabs=_isEn()?['Overview','Diagnostics','Mods','Compare','Worlds','Studio']:['Обзор','Диагностика','Моды','Сравнение','Миры','Студия'];
    const opts=items.map(i=>option(i.id,i.name)).join('');
    const selectors=tab>0&&tab<5&&inst?'<div class="nc-tools"><select id="nc-source">'+opts+'</select>'+([3,4].includes(tab)&&peer?' → <select id="nc-peer">'+items.filter(i=>i.id!==id).map(i=>option(i.id,i.name)).join('')+'</select>':'')+'</div>':'';
    const lang=_isEn()?'en':'ru';
    if(view.dataset.lang!==lang){
      view.dataset.lang=lang;
      view.innerHTML='<div class="view-header"><div><h1>'+tr('Центр управления','Control Center')+
        '</h1><p class="subtitle" id="nc-caption"></p></div><small id="nc-monitor"></small></div>'+
        '<div class="nc-rail"><div class="segmented" id="nc-tabs">'+tabs.map((title,k)=>
        '<button class="seg-btn" id="nc-tab'+k+'">'+title+'</button>').join('')+
        '</div></div><div id="nc-filters"></div><div id="nc-body"></div>';
      tabs.forEach((_,k)=>$('tab'+k).onclick=()=>{if(tab!==k){tab=k;render();}});
    }
    const captions=_isEn()?['Playtime and recent sessions','Memory, mod health and logs','Manage groups of mods','Compare two instances','Back up and transfer worlds','Appearance and downloads']:
      ['Время в игре и последние сессии','Память, состояние модов и журнал ошибок','Управление группами модов','Различия между двумя сборками','Копирование и перенос миров','Оформление и загрузки'];
    $('caption').textContent=captions[tab];
    tabs.forEach((_,k)=>{
      $('tab'+k).classList.toggle('active',k===tab);
      $('tab'+k).setAttribute('aria-pressed',String(k===tab));
    });
    _syncSegmentedSlider($('tabs'));
    $('tab'+tab).scrollIntoView({block:'nearest',inline:'nearest'});
    dom('filters',selectors);
    dom('body','<div class="nc-loading" role="status">'+tr('Загрузка…','Loading…')+'</div>');
    if($('source')) { $('source').value=iid; $('source').onchange=e=>{iid=e.target.value;render();}; }
    if($('peer')) { $('peer').value=peer; $('peer').onchange=e=>{peer=e.target.value;render();}; }
    monitor();
    try {
      if(tab===0){const rows=await api().center_history(); if(current()) dom('body',stats(rows));return;}
      if(tab===5){studio();return;}
      if(!inst){dom('body',tr('Создай первую сборку','Create an instance'));return;}
      if(tab===1){
        const [health,crash,m]=await Promise.all([api().check_instance_mod_health(id),api().analyze_crash(id),api().center_monitor()]);
        if(!current())return;
        const ram=Math.min(8192,Math.floor(m.total/1024)*512,health.total_jars>=150?8192:health.total_jars>=60?6144:health.total_jars?4096:3072);
        const issues=[...health.duplicates.map(d=>row(d.mod_id,d.files.join(', '))),...health.loader_mismatch.map(d=>row(d.filename,d.jar_loaders.join(', '))),...health.missing.map(d=>row(d.dep_id,d.required_by.join(', ')))];
        dom('body',card(tr('Память сборки','Instance memory'),row(tr('Память · МБ','RAM · MB'),inst.ram_mb+' → '+ram)+
          '<p>'+tr('Оценка по объёму памяти и числу модов. Учитывай другие запущенные игры.','Estimate based on RAM and mod count. Allow for other games.')+'</p>'+button('ram',tr('Применить','Apply RAM')))+
          card('JAR · CRC',button('check',tr('Проверить активные моды','Check active mods'))+'<div id="nc-result"></div>')+
          card(tr('Диагностика модов · ','Mod health · ')+health.total_jars+' JAR',issues.join('')||tr('Дублей, несовместимых загрузчиков и пропущенных зависимостей не найдено','No duplicates, loader mismatches or missing dependencies found'))+
          card(tr('Анализ журнала','Log analysis'),crash.issues?.map(x=>row(x.title,x.detail)).join('')||tr('Нет известных признаков ошибки','No known issue found')));
        bind('check',async()=>{
          dom('result','…');
          const report=await api().center_check_jars(id);
          if(current())dom('result',row(tr('Проверено','Checked'),report.total)+row(tr('Ошибки чтения','Read errors'),report.failed.length)+report.failed.map(f=>row(f,'×')).join(''));
        });
        bind('ram',async()=>{if(busy(id))throw Error(tr('Закрой игру','Stop the game'));const updated=await api().update_instance(id,{ram_mb:ram}); Object.assign(inst,updated);if(current())render();});
        $('ram').disabled=ram<2048||ram===inst.ram_mb||busy(id);
      }
      if(tab===3){
        if(!other){dom('body',tr('Для сравнения нужны две сборки','Two instances required'));return;}
        const [a,b]=await Promise.all([api().list_installed_mods(id),api().list_installed_mods(other)]);
        if(!current())return;
        const diff=(x,y)=>{const names=new Set(y.map(m=>m.filename));return x.filter(m=>!names.has(m.filename));};
        const side=(i,x,y)=>{const d=diff(x,y);return card(i.name+' · '+d.length,row(i.mc_version,i.loader+' '+(i.loader_version||''))+row('RAM',i.ram_mb+' MB')+d.map(m=>row(m.filename,m.enabled?tr('Вкл.','On'):tr('Выкл.','Off'))).join(''));};
        dom('body','<p>'+tr('Различия по именам файлов и состоянию модов','Differences by file name and enabled state')+'</p><div class="nc-grid">'+side(inst,a,b)+side(item(other),b,a)+'</div>');
      }
      if(tab===2){
        const mods=await api().list_installed_mods(id);
        if(!current())return;
        dom('body',card(tr('Пакетное управление','Batch management'),'<p>'+tr('Перед изменением создаётся снимок. Для диагностики отключи половину модов, проверь запуск и повтори с оставшимися. Восстановление — в снимках сборки.','A snapshot is saved before changes. Disable half to narrow down issues. Restore via snapshots.')+'</p><div class="nc-tools"><input id="nc-search" placeholder="'+tr('Поиск','Search')+'">'+button('all',tr('Все видимые','All visible'))+button('half',tr('Половина активных','Half of enabled'))+button('enable',tr('Включить','Enable'))+button('disable',tr('Выключить','Disable'))+'</div>'+mods.map((m,k)=>'<label class="nc-mod"><input type="checkbox" value="'+k+'">'+esc(m.filename)+'<small>'+esc(m.source)+'</small></label>').join('')));
        const labels=[...view.querySelectorAll('.nc-mod')];
        $('search').oninput=e=>labels.forEach(l=>l.hidden=!l.textContent.toLowerCase().includes(e.target.value.toLowerCase()));
        const visible=()=>labels.filter(l=>!l.hidden).map(l=>l.firstChild);
        bind('all',()=>{const list=visible(),on=list.some(c=>!c.checked); list.forEach(c=>c.checked=on);});
        bind('half',()=>{const list=visible().filter(c=>mods[c.value].enabled);visible().forEach(c=>c.checked=false);list.slice(0,Math.ceil(list.length/2)).forEach(c=>c.checked=true);});
        for(const a of ['enable','disable'])bind(a,async()=>{
          const files=visible().filter(c=>c.checked).map(c=>mods[c.value]).filter(m=>m.enabled===(a==='disable')).map(m=>m.filename);
          if(files.length&&confirm($(a).textContent+' · '+files.length+'?')){await api().center_action(id,a,files);if(current())render();}
        });
      }
      if(tab===4){
        const [worlds,trash]=await Promise.all([api().list_worlds(id),api().center_action(id,'list')]);
        if(!current())return;
        dom('body',worlds.map((w,k)=>card(w.name,row(w.folder,new Date(w.last_played).toLocaleDateString(tr('ru-RU','en-US')))+'<div class="nc-tools">'+button('size'+k,tr('Размер','Size'))+button('backup'+k,tr('Копия ZIP','Back up'))+(other?button('copy'+k,tr('Копировать в ','Copy to ')+item(other).name):'')+button('trash'+k,tr('В корзину','Trash'))+'</div>')).join('')+card(tr('Корзина','Trash'),trash.map((n,k)=>'<div class="nc-row">'+esc(n)+button('undo'+k,tr('Вернуть','Restore'))+'</div>').join('')||'—'));
        worlds.forEach((w,k)=>{
          bind('size'+k,async()=>{const el=$('size'+k);el.textContent=formatBytes(await api().center_action(id,'size',w.folder));});
          bind('backup'+k,async()=>{const r=await api().create_world_backup(id,w.folder);showToast(r.filename,'success');});
          for(const a of other?['copy','trash']:['trash'])bind(a+k,async()=>{
            if(confirm($(a+k).textContent+' · '+w.name+'?')){const result=await api().center_action(id,a,w.folder,other);showToast(result,'success');if(current())render();}
          });
        });
        trash.forEach((n,k)=>bind('undo'+k,async()=>{await api().center_action(id,'undo',n);if(current())render();}));
      }
    }catch(e){if(current())$('body').textContent=String(e);}
  }
  function studio(){
    const choices={nova_widgets:tr('Виджет времени на главной','Home playtime widget'),nova_sound:tr('Тихие звуки кнопок','Soft clicks'),nova_cursor:tr('Курсор в цвет темы','Accent cursor'),nova_sky:tr('Звёзды на фоне','Starfield'),nova_eco:tr('Отключать анимации во время игры','Pause animations in game'),nova_backup:tr('Копировать миры в ZIP перед каждым запуском (занимает место)','Back up worlds before every launch (uses disk space)')};
    dom('body',card(tr('Оформление и поведение','Appearance and behavior'),Object.entries(choices).map(([key,title])=>'<label class="nc-mod"><input type="checkbox" id="nc-'+key+'" '+(state.settings[key]?'checked':'')+'>'+title+'</label>').join('')+
      '<div class="nc-tools">'+tr('Параллельные загрузки сборок','Parallel pack downloads')+'<select id="nc-workers">'+[1,2,4,6,8,10,12].map(n=>option(n,n)).join('')+'</select></div><div class="nc-tools">'+tr('Лимит на сборку · МиБ/с','Pack limit · MiB/s')+'<select id="nc-rate">'+option(0,'∞')+[1,2,5,10,20,50,100].map(n=>option(n,n)).join('')+'</select>'+button('save',tr('Сохранить','Save'))+'</div>')+
      card(tr('Перенос оформления','Transfer appearance'),'<p>'+tr('Сохрани тему в общей папке и импортируй на втором ПК. Аккаунты и файлы обоев не включаются.','Save a theme to a shared folder and import on the second PC. Accounts and wallpaper files are excluded.')+'</p><div class="nc-tools">'+button('export',tr('Экспорт темы','Export theme'))+button('import',tr('Импорт темы','Import theme'))+'</div>'));
    $('rate').value=state.settings.pack_mbps||0;
    $('workers').value=state.settings.download_workers||8;
    bind('save',async()=>{
      const changes={pack_mbps:Number($('rate').value),download_workers:Number($('workers').value)};
      for(const k in choices) changes[k]=$(k).checked;
      Object.assign(state.settings,await api().save_settings(changes));
      mode();showToast(tr('Сохранено','Saved'),'success');
    });
    bind('export',async()=>{if(await api().center_theme(false))showToast(tr('Тема сохранена','Theme saved'),'success');});
    bind('import',async()=>{if(confirm(tr('Заменить оформление?','Replace theme?'))){
      const s=await api().center_theme(true);if(s){applySettingsToUI(s);mode();if(active())render();}
    }});
  }
  window.novaCenterMode=mode;
  window.novaCenterSwitch=()=>{
    clearInterval(timer);generation++;
    if(active()){render();timer=setInterval(monitor,2500);}
  };
  mode();
})();

