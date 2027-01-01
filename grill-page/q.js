const PAGE = {session: '__SESSION__', ticket: 'KIT-n'}; // where this page came from: the tmux session name and the ticket
const Q = [
{id:'Q1',p:0,t:'Sample 1: approval limit on a purchase order',mod:'Purchase orders (sample card)',q:'When an approved order is raised, does it check the budget again?',ex:'Order ORD-101 approved at 400; raised to 460; budget left 30.',rec:'a',why:'A raised order spends more; the check keeps the budget honest.',o:[
{k:'a',t:'Re-check; over budget goes back for approval',m:'<div class="nv">ORD-101 raised</div>Over budget by 30: sent for approval'},
{k:'b',t:'Keep as is: approval stands, no re-check',m:'ORD-101 raised, stays Approved'}]},
{id:'Q2',p:1,t:'Sample 2: what a short close frees',mod:'Purchase orders, short close (sample card)',q:'When an order is closed short, what is freed?',ex:'Order of 500 bags, 480 received, closed short.',rec:'a',why:'It matches what the code does today.',o:[
{k:'a',t:'Receipt side only (what is built today)',m:'Order closed at 480; 20 bags no longer expected'},
{k:'b',t:'Also free the unspent budget',m:'Order closed at 480; budget for 20 bags released'},
{k:'c',t:'Ask the user each time',m:'A dialog asks: free the budget? Yes or No'}]},
{id:'Q3',p:2,t:'Sample 3: print a rejection note',mod:'Goods receipt (sample card)',q:'Print a rejection note document?',ex:'A receipt rejects 20 bags.',rec:'a',why:'No user has asked for it yet.',o:[
{k:'a',t:'Not built for now',m:'Rejected quantity shows on the receipt only'},
{k:'b',t:'Build the print',m:'Rejection note RN-001 as a PDF'}]},
];
