// One static accounting month. Inputs are already adjusted by town, weather and governance.
function assess(cfg, c, land=100, household=100, cap=0, request=0, hidden=0, cloth=0) {
  const registered=100-hidden;
  const ordinary=c.grain-c.estate;
  const family=Math.min(c.home,ordinary);
  const surplus=ordinary-family;
  const entitled=Math.floor(c.area*cfg.grainPerWorkedKm2*land*registered/10000);
  const estateIn=Math.min(c.estate,c.room);
  const rent=Math.min(entitled,surplus,c.room-estateIn);
  const kept=surplus-rent;
  const oldIn=Math.min(c.grain,c.room);
  // Public flows after the monthly civilian/garrison cereal requirement,
  // before drawing stored grain, meat, fish, aid, or imports.
  const oldNet=oldIn-c.home-c.army;
  const net=estateIn+rent-(c.home-family)-c.army;
  const due=Math.floor(c.house*household*registered/10000);
  const silk=Math.min(cloth,c.silkRoom,Math.floor(due/c.silk));
  const cash=due-silk*c.silk+c.market;
  // A hypothetical real project requests the same crew for three 10-day shifts.
  // Existing jobs are never released. Hire from the same unassigned residents.
  const service=Math.min(request,c.free,Math.floor(c.population*registered*cap/10000));
  const fee=cfg.shifts*cfg.hireGoldPerTeamPerTurn;
  const budget=Math.max(0,c.cash-c.wages);
  const hired=Math.min(request-service,c.free-service,Math.floor(budget/fee)*cfg.hireTeam);
  const expense=Math.ceil(hired/cfg.hireTeam)*fee;
  const gap=request-service-hired;
  const balance=cash-expense-c.wages;
  return {family,entitled,rent,estateIn,kept,oldNet,net,due,silk,cash,service,hired,expense,gap,balance};
}
if(typeof module!=='undefined') module.exports=assess;

// B settles only the change in an identified portion of the current public receipt.
// Owned stores and private carry are different accounts. Grain borrowed is also owed.
function delta(cfg, revision, c, a, land, hidden, history) {
  const oldIn=Math.min(c.grain,c.room);
  const quota=Math.min(c.area*cfg.grainPerWorkedKm2,Math.max(0,oldIn-c.estate-c.home));
  const listed=Math.floor(quota*(100-hidden)/100);
  const outside=quota-listed;
  const previous=history ? listed-Math.floor(listed*revision.previousLevy/100) : 0;
  const bill=Math.floor(listed*land/100);
  const rebate=Math.max(0,listed-bill);
  const requested=Math.max(0,bill-listed);
  const loan=Math.min(requested, Math.floor(previous*revision.maximumRecallPercent/100),
                      c.room-oldIn+outside+rebate);
  const incoming=oldIn-outside-rebate+loan;
  const reserve=previous+rebate-loan;
  const flow=a.oldNet+incoming-oldIn;
  return {quota,listed,outside,previous,rebate,requested,loan,incoming,reserve,flow};
}
if(typeof module!=='undefined') module.exports.delta=delta;
