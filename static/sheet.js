// fetch-and-ship/static/sheet.js
import { START, byId, el, go, shape } from './app.js';
import { showLabels } from './label.js';

const FILE = 'fetch-and-ship-boxes.csv';
const petNames = (box) => box.pets.map((pet) => pet.name).join(' and ');
const COLUMNS = [
    ['Sent', (box) => box.sent], ['Customer', (box) => box.customer], ['Pet', petNames],
    ['In the box', (box) => box.items], ['Tracking', (box) => box.tracking],
];
let boxes = START.boxes;

/** A cell that starts like a formula gets an apostrophe, so a spreadsheet reads it as text. */
function cell(value) {
    const text = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value;
    return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

function download() {
    const columns = [...COLUMNS, ['Ticket number', (box) => box.ticket]];
    const lines = [columns.map(([name]) => name), ...boxes.map((box) => columns.map(([, read]) => read(box)))];
    // The byte order mark tells Excel the file is UTF-8.
    const text = `\ufeff${lines.map((line) => line.map(cell).join(',')).join('\r\n')}\r\n`;
    const url = URL.createObjectURL(new Blob([text], { type: 'text/csv' }));
    el('a', { href: url, download: FILE }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function titled(text, back = null) {
    byId('label-number').hidden = Boolean(back);
    byId('label-text').textContent = text;
    byId('again').hidden = Boolean(back);
    byId('back').hidden = !back;
    byId('back').onclick = () => {
        go('sheet', 'sheet');
        byId(back)?.focus();
    };
}

function row(box) {
    const see = `see-${box.tracking}`;
    const pets = el('span', { class: 'pets' }, ...box.pets.map((pet) => shape(`face-${pet.kind}`, 'small-face')),
        petNames(box));
    return el('tr', { role: 'row', class: box.new ? 'new' : null },
        ...COLUMNS.map(([name, read]) => el('td', { role: 'cell', class: `cell-${name.split(' ').at(-1).toLowerCase()}` },
            name === 'Pet' ? pets : read(box))),
        el('td', { role: 'cell', class: 'cell-see' }, el('button', {
            type: 'button', id: see, class: 'link', 'aria-label': `See label ${box.tracking}`,
            onclick: () => {
                showLabels([box]);
                titled(`Sent ${box.sent.toLowerCase()}`, see);
                go('label', 'sheet');
            },
        }, 'See label')));
}

function drawRows() {
    byId('rows').replaceChildren(...boxes.map(row));
}

document.addEventListener('shipped', (event) => {
    boxes = [...event.detail].reverse().concat(boxes.map((box) => ({ ...box, new: false })));
    titled('It’s on its way!');
    drawRows();
});
byId('sheet-head').append(...COLUMNS.map(([name]) => el('th', { role: 'columnheader', scope: 'col' }, name)), el('td'));
byId('download').addEventListener('click', download);
drawRows();
