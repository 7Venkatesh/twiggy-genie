const assert=require("node:assert/strict");
const {fullGenieMatches,whatsappDraftUrl,latestAndOlder}=require("./static/genie-ui.js");
const rows=Array.from({length:29},(_,i)=>({items:[{id:"D"+i,quantity:1}],total:i+100,eta:20}));
assert.equal(fullGenieMatches({matches:rows.slice(0,4)},{active:true,rows}).length,29);
assert.equal(fullGenieMatches({matches:[]},{active:true,rows}).length,0);
assert.equal(fullGenieMatches({matches:rows.slice(1,5)},{active:true,rows}).length,4);
assert.equal(fullGenieMatches({matches:rows.slice(0,4)},{active:false,rows}).length,4);
const url=new URL(whatsappDraftUrl({items:[{restaurant:"Demo cafe",name:"Dosa & chutney",price:80,quantity:2}],destination:{city:"Bengaluru",address:"PRIVATE ADDRESS"},total:180,delivery:20,eta:22}));
assert.equal(url.origin,"https://wa.me");assert.equal(url.pathname,"/");
const message=url.searchParams.get("text");
assert.ok(message.includes("2 x Dosa & chutney"));assert.ok(message.includes("Total: INR 180"));
assert.ok(message.includes("SIMULATED ORDER"));assert.ok(!message.includes("PRIVATE ADDRESS"));
console.log("8 UI helper assertions passed");

const history=[{user:"a"},{user:"b"},{user:"c"}];assert.equal(latestAndOlder(history).latest.user,"c");assert.deepEqual(latestAndOlder(history).older.map(x=>x.user),["b","a"]);assert.deepEqual(history.map(x=>x.user),["a","b","c"]);console.log("Latest first, older history below assertions passed");
