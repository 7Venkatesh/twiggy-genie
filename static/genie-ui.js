"use strict";
// Use the full server-validated browse list only when it agrees with the
// context's ranked featured items. Never replace a clarification with stale data.
function fullGenieMatches(data,menu){
  const picks=Array.isArray(data.matches)?data.matches:[];
  const rows=Array.isArray(menu.rows)?menu.rows:[];
  const signature=m=>JSON.stringify([m.items[0].id,m.items[0].quantity,m.total,m.eta]);
  return picks.length && menu.active && rows.length>=picks.length &&
    picks.every((m,i)=>signature(m)===signature(rows[i]))?rows:picks;
}
function whatsappDraftUrl(bill){
  const lines=["Twiggy Genie — SIMULATED ORDER (demo only, do not fulfil)",
    "Restaurant: "+bill.items[0].restaurant,"City: "+bill.destination.city];
  for(const item of bill.items)lines.push(item.quantity+" x "+item.name+" — INR "+item.price*item.quantity);
  lines.push("Delivery: INR "+bill.delivery,"Total: INR "+bill.total,
    "Estimated delivery: "+bill.eta+" minutes","No real order or payment has been placed.");
  const url=new URL("https://wa.me/");
  url.searchParams.set("text",lines.join("\n"));
  return url.toString();
}
function latestAndOlder(history){
 const list=Array.isArray(history)?history:[];
 return {latest:list.at(-1)||null,older:list.slice(0,-1).reverse()};
}
if(typeof module!=="undefined")module.exports={fullGenieMatches,whatsappDraftUrl,latestAndOlder};
