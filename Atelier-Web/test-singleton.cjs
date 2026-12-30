const helper=require('./singleton.cjs');
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const test='test-'+process.pid;
let reminders=0;
helper(lease=>{
 const child=spawn(process.execPath,['-e',"require('./singleton.cjs')(()=>process.exit(4),()=>{},'"+test+"')"],{cwd:__dirname,windowsHide:true});
 child.once('exit',code=>{
   lease.close();
   assert.equal(code,0);
   assert.equal(reminders,1);
   console.log('Double ouverture du lanceur : une seule instance.');
 });
},()=>reminders++,test);
