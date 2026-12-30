const fs = require('node:fs')
const path = require('node:path')
const manual = fs.readFileSync(path.join(__dirname,'../MANUEL-ATELIER-CURIO-2.md'),'utf8')
fs.writeFileSync(path.join(__dirname,'public/guide-data.js'),'export default '+JSON.stringify(manual)+'\n')
