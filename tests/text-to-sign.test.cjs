const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const Module = require('node:module');
function load(file, overrides = {}, cache = new Map()) {
  file = path.resolve(file);
  if (cache.has(file)) return cache.get(file).exports;
  const mod = new Module(file, module); cache.set(file, mod);
  mod.filename = file; mod.paths = module.paths;
  mod.require = (name) => {
    if (name in overrides) return overrides[name];
    if (name.startsWith('@/') || name.startsWith('.')) {
      const base = name.startsWith('@/') ? path.resolve('src', name.slice(2)) : path.resolve(path.dirname(file), name);
      const target = [base, base+'.ts', base+'.tsx', path.join(base,'index.ts')].find(p => fs.existsSync(p) && fs.statSync(p).isFile());
      if (target) return load(target, overrides, cache);
    }
    return require(name);
  };
  mod._compile(ts.transpileModule(fs.readFileSync(file,'utf8'), { compilerOptions: { module:ts.ModuleKind.CommonJS, target:ts.ScriptTarget.ES2022, jsx:ts.JsxEmit.ReactJSX } }).outputText, file);
  return mod.exports;
}
const { AvatarPlayback, frameDelay } = load('src/utils/avatarPlayback.ts');
const animation = sign => ({ success:true, sign, frames:30, fps:20, canvas_size:[1280,720], final_frame_hold_ms:300,
  animation_frames:Array.from({length:30}, (_,i)=>`data:image/jpeg;base64,${sign}-${i}`) });
const flush = async () => { for(let i=0;i<20;i++) await Promise.resolve(); };
async function main() {
  let nextId=0, timers=new Map(), elapsed=0;
  const originalSet=global.setTimeout, originalClear=global.clearTimeout;
  global.setTimeout=(fn,delay)=>{const id=++nextId;timers.set(id,{fn,delay});return id;};
  global.clearTimeout=id=>timers.delete(id);
  const tick=async()=>{const [id,timer]=timers.entries().next().value;timers.delete(id);elapsed+=timer.delay;timer.fn();await flush();};
  let state, emitted=[];
  const make=(fetch=async sign=>animation(sign))=>new AvatarPlayback(fetch,async()=>{},s=>{state=s;emitted.push(s);});
  try {
    for(const speed of [0.5,0.75,1]) {
      emitted=[];elapsed=0;const p=make();p.setSpeed(speed);p.start(['Hello']);await flush();
      while(timers.size) await tick();
      assert.equal(state.status,'complete');
      assert.deepEqual(emitted.filter(s=>s.status==='playing').map(s=>s.frame),Array.from({length:30},(_,i)=>i));
      assert.ok(Math.abs(elapsed-(1500/speed+300))<0.001);
      assert.equal(frameDelay(animation('Hello'),speed,29),50/speed+300);
      p.dispose();
    }
    console.log('PASS: all 30 frames at 0.5x/0.75x/1x; 3300/2300/1800ms including fixed hold');
    emitted=[];const p=make();p.start(['Hello','Good Morning','How are you','Cat','Thank you','Cat']);await flush();
    await tick();p.toggle();assert.equal(state.status,'paused');assert.equal(timers.size,0);
    p.setSpeed(0.75);assert.equal(timers.size,0);p.toggle();assert.equal(timers.size,1);
    while(timers.size) await tick();
    assert.deepEqual(emitted.filter(s=>s.status==='playing'&&s.frame===0).map(s=>s.sign),['Hello','Good Morning','How are you','Cat','Thank you','Cat']);
    p.replay();await flush();assert.equal(state.sign,'Hello');assert.equal(state.frame,0);
    p.clear();assert.equal(state.status,'idle');assert.equal(state.image,'');assert.equal(timers.size,0);
    console.log('PASS: pause/resume, speed changes, multiword ordering, repetitions, replay and clear');
    let resolveOld;
    const late=make(sign=>sign==='Old'?new Promise(resolve=>resolveOld=resolve):Promise.resolve(animation(sign)));
    late.start(['Old']);late.start(['Fish']);await flush();resolveOld(animation('Old'));await flush();assert.equal(state.sign,'Fish');
    late.dispose();assert.equal(timers.size,0);
    const bad=make(async()=>{throw new Error('Disconnected');});bad.start(['Hello']);await flush();assert.equal(state.status,'error');assert.equal(state.error,'Disconnected');
    console.log('PASS: stale response rejection, unmount timer cleanup, backend failure state');
    let calls=0;
    const { AnimationCache, textToSign }=load('src/services/textToSign.ts',{'./api':{api:{
      get:async url=>{calls++;if(url==='/supported_signs')return {success:true,dictionary:[{sign:'Cat',phrase:'cat',has_avatar_animation:true},{sign:'A',phrase:'a',has_avatar_animation:false}]};return animation(new URL(url,'http://local').searchParams.get('sign'));},
      post:async()=>({success:true,matched_signs:['Cat','Cat'],token_details:[{input:'cat',sign:'Cat',status:'playable'},{input:'dragon',sign:null,status:'unsupported'},{input:'cat',sign:'Cat',status:'playable'}]})
    }}});
    const cache=new AnimationCache(), signal=new AbortController().signal;
    const shared=await Promise.all([cache.get('Hello',signal),cache.get('Hello',signal)]);assert.equal(calls,1);assert.equal(shared[0],shared[1]);
    await cache.get('Hello',signal);assert.equal(calls,1);
    for(let i=0;i<17;i++)await cache.get('Sign'+i,signal);
    assert.equal(cache.entries.size,8);assert.ok(cache.bytes<=16*1024*1024);
    assert.deepEqual((await textToSign.supported(signal)).map(x=>x.sign),['Cat']);
    assert.deepEqual((await textToSign.convert('cat dragon cat',signal)).token_details.map(x=>x.status),['playable','unsupported','playable']);
    cache.clear();assert.equal(cache.bytes,0);
    console.log('PASS: pending request sharing, cached replay reuse, LRU bounds, playable-only vocabulary and ordered tokens');
  } finally { global.setTimeout=originalSet;global.clearTimeout=originalClear; }
  const React=require('react'),{renderToStaticMarkup}=require('react-dom/server'),{MemoryRouter}=require('react-router-dom');
  const overrides={'@/services/textToSign':{AnimationCache:class{},textToSign:{}},'@/utils/constants':{API_BASE_URL:'http://127.0.0.1:5001',GITHUB_URL:'#',DOCS_URL:'/docs'}};
  const {ModeSelection}=load('src/pages/ModeSelection/ModeSelection.tsx',overrides);
  const html=renderToStaticMarkup(React.createElement(MemoryRouter,null,React.createElement(ModeSelection)));
  for(const title of ['Letter Recognition','Word Recognition','Sentence Recognition','Text-to-Sign Conversion'])assert.ok(html.includes(title));
  assert.ok(html.includes('Coming Soon')&&html.includes('Convert written text into sign language using avatar animation.'));
  const {TextToSign}=load('src/pages/TextToSign/TextToSign.tsx',overrides);
  const page=renderToStaticMarkup(React.createElement(MemoryRouter,null,React.createElement(TextToSign)));
  assert.ok(page.includes('aria-expanded="false"')&&page.includes('Your sign animation will appear here.'));
  assert.ok(page.includes('value="0.5" selected=""'));
  const {AvatarVocabularySidebar}=load('src/components/AvatarVocabularySidebar/AvatarVocabularySidebar.tsx');
  const sidebar=renderToStaticMarkup(React.createElement(AvatarVocabularySidebar,{open:true,signs:Array.from({length:17},(_,i)=>({sign:'Sign'+i})),loading:false,error:'',onSelect:()=>{},onRetry:()=>{}}));
  assert.ok(sidebar.includes('Sign16')&&sidebar.includes('overflow-y-auto'));
  console.log('PASS: rendered four-card menu, disabled sentence card, initial placeholder, hidden sidebar, default speed and 17-item sidebar');
}
main().catch(error=>{console.error(error);process.exitCode=1;});
