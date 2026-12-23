// fetch-and-ship/static/label.js
import { START, byId, el, shape } from './app.js';

function label(box, sliding) {
    return el('li', { class: 'paper' }, el('div', { class: sliding ? 'label sliding' : 'label' },
        el('div', { class: 'band' }, START.carrier, shape('icon-truck', 'big-icon')),
        el('div', { class: 'to' }, ...[box.customer, box.street, box.town].map((line) => el('div', {}, line))),
        el('div', { class: 'contents' }, `${box.part} · ${box.items}`),
        el('div', { class: 'bars', 'aria-hidden': 'true' }),
        el('div', { class: 'tracking' }, box.tracking),
        el('div', { class: 'void' }, 'Demo: not valid for shipping')));
}

/** Puts one label for each box in the printer, sliding out when the boxes have just shipped. */
export function showLabels(boxes, sliding = false) {
    byId('sent').replaceChildren(...boxes.map((box) => label(box, sliding)));
    byId('printer').classList.toggle('wide', boxes.length > 1);
    byId('print-text').textContent = ['Print or save as PDF', 'Print both labels'][boxes.length - 1] || 'Print all labels';
}

document.addEventListener('shipped', (event) => showLabels(event.detail, true));
// A label left sliding would slide again each time its screen is shown.
byId('sent').addEventListener('animationend', (event) => event.target.classList.remove('sliding'));
byId('print').addEventListener('click', () => window.print());
