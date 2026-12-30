// The Pages build loads this adapter. Python deployments always use the HTTP ledger.
window.workshopDemo = (action, token, data) => {
  const run = () => {
    const now = Math.floor(Date.now()/1000);
    const key = 'seatline.demo.v1';
    const entries = JSON.parse(localStorage.getItem(key) || '{}');
    const seats = {};
    for (const row of 'ABCDEF') {
      for(let n=1;n<=10;n++) seats[row+n] = 'free';
    }
    for(const id of 'A4 A5 A6 B1 B2 B8 B9 C3 C7 C8 D6 E4 E5 F1 F2 F3'.split(' ')) seats[id]='booked';
    for(const [id,entry] of Object.entries(entries)){
      if(entry.status==='held' && entry.expires<=now) entry.status='expired';
      if(entry.status==='booked'||entry.status==='held'){
        for(const seat of entry.seats) seats[seat]=entry.status;
      }else if(id!==token && entry.created < now-3600) delete entries[id];
    }
    const mine = entries[token] || null;
    if(action==='seats') return {seats,mine,now,limit:4,ttl:120};
    if(action==='hold' && !mine){
      if(!data.seats.length || data.seats.length>4 || data.seats.some(id=>seats[id]!=='free'))
        throw Error('Seat availability changed. Pick again.');
      entries[token]={seats:data.seats, created:now,status:'held', expires:now+120};
    }else if(action==='confirm' && mine?.status==='held'){
      mine.status='booked';
      mine.reference='SL-'+crypto.randomUUID().slice(0,8).toUpperCase();
    }else if(action==='cancel' && mine?.status==='booked'){
      mine.status='released';
    }else if(action==='release' && mine?.status==='held'){
      mine.status='released';
    }else if(!mine || mine.status==='expired'){
      throw Error('Your hold expired.');
    }
    localStorage.setItem(key,JSON.stringify(entries));
    return entries[token];
  };
  return navigator.locks ? navigator.locks.request('workshop-reservations', run) : run();
};
