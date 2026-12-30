'use strict';
// Le canal nomm? ne transporte aucune commande de la machine.
const net = require('node:net');
const {createHash}=require('node:crypto');
const {userInfo}=require('node:os');
module.exports=function singleton(onReady,onActivate,label=__dirname){
  const key=createHash('sha256').update(label+'|'+userInfo().username).digest('hex').slice(0,20);
  const channel='\\\\.\\pipe\\CurioAtelier-'+key;
  const lease=net.createServer(socket=>{
    socket.on('error',()=>{});
    socket.end();
    onActivate();
  });
  lease.on('error',err=>{
    if(err.code!=='EADDRINUSE')throw err;
    const request=net.connect(channel);
    request.on('error',()=>{process.exitCode=1;});
    request.on('connect',()=>request.end());
  });
  lease.listen(channel,()=>onReady(lease));
};
