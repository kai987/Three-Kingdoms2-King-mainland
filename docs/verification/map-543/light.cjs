// Same file patterns as unified-districts/check.sh. Avoid a Node startup per file.
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const {Worker}=require('node:worker_threads');
const files=(dir,end)=>fs.readdirSync(dir).filter(x=>end.test(x)).sort().map(x=>dir+'/'+x);
(async()=>{
 const sources=files('game',/\.js$/);
 for(const file of sources){
  const source=fs.readFileSync(file,'utf8');
  if(/^(import |export )/m.test(source))require('node:child_process').execFileSync(process.execPath,['--check',file]);
  else new vm.Script(source,{filename:file});
 }
 console.log('Syntax OK',sources.length);
 const tests=process.argv.length>2?process.argv.slice(2):files('tests',/^test_remake_.*\.cjs$/);
 for(const file of tests){
  console.log(file);
  await new Promise((resolve,reject)=>{
   const worker=new Worker(path.resolve(file));
   worker.once('error',reject);
   worker.once('exit',code=>code?reject(new Error(file+' exit '+code)):resolve());
  });
 }
 console.log('Tests OK',tests.length);
})().catch(error=>{console.error(error);process.exitCode=1;});
