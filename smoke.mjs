import assert from 'node:assert/strict';
import {chromium} from 'playwright-core';
const base='https://campus-lab-groot736.auralbasin4.chatgpt.site';
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true});
try {
  const pages=await Promise.all([1366,375].map(async width=>{
    const p=await browser.newPage({viewport:{width,height:880}});
    p.setDefaultTimeout(12000);
    p.on('pageerror',e=>console.error('app error',e.message.slice(0,130)));
    p.on('response',r=>{ if(r.status()>=400) console.error(r.status(),new URL(r.url()).pathname); });
    return p;
  }));
  async function open(slug){
    await Promise.all(pages.map(async p=>{
      await p.goto(base+'/'+slug+'/');
      console.log(slug,await p.title());
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    }));
  }
  const [one,two]=pages;
  await open('seatline');
  const seat=one.locator('#grid button:enabled').last();
  const id=await seat.innerText();
  const check=status=>two.getByRole('button',{name:id+' '+status,exact:true}).waitFor();
  await seat.click();
  await one.click('#primary');
  await one.getByText('Seats reserved').waitFor();
  await one.click('#primary');
  await one.getByText('You’re booked').waitFor();
  await check('booked');
  one.once('dialog',d=>d.accept());
  await one.click('#cancel');
  await check('free');
  console.log('PASS cross-session confirm and cancel');
  await open('unilib');
  const book=p=>p.locator('article').filter({hasText:'Modern Operating Systems'});
  await book(one).getByText('Reserve book').click();
  await book(one).getByText('Borrow book').click();
  await two.reload();
  await book(two).getByText('On loan').waitFor();
  await book(one).getByText('Renew +15 min').click();
  await book(one).getByText('Already renewed').waitFor();
  await book(one).getByText('Return book').click();
  await book(one).getByText('Reserve book').waitFor();
  await two.reload();
  await book(two).getByText('Reserve book').waitFor();
  console.log('PASS shared hold, checkout, renewal and return');
} finally {await browser.close();}
