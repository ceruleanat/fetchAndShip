// fetch-and-ship/static/app.js
export const START = JSON.parse(document.getElementById('start').textContent);
const NO_ANSWER = 'That didn’t go through. Try again.';
const ANSWER_WAIT = 10000;
const SVG = 'http://www.w3.org/2000/svg';
const SCREENS = ['find', 'pack', 'label', 'sheet'];
const PACKING = ['find', 'pack'];
// Edits the page can apply by itself, so a tick or a ticket number survives a lost connection.
const KEPT = {
    tick: (draft, { item, on }) => ({
        ...draft, items: [...draft.items.filter((each) => each !== item), ...(on ? [item] : [])],
    }),
    ticket: (draft, { value }) => ({ ...draft, ticket: value }),
};

// The visitor's whole session. It lives only in this tab, so a refresh clears it.
let edits = [];
let view = START;
let screen = 'find';
let drawn = 'find';
// The tab the screen belongs to, and the packing screen its own tab goes back to.
let section = 'pack';
let resume = 'find';
let notice = '';
// The message on the page now. Only the packing screens have room for one.
let read = '';
// How many of `edits` the server has checked; the rest were kept while it did not answer.
let checked = 0;
let queue = Promise.resolve();
let pending = 0;
let latest = null;
let pointerUp = Promise.resolve();

export const byId = (id) => document.getElementById(id);

export function el(tag, props = {}, ...children) {
    const node = document.createElement(tag);
    for (const [name, value] of Object.entries(props)) {
        if (name.startsWith('on')) node.addEventListener(name.slice(2), value);
        else if (value === true) node.setAttribute(name, '');
        else if (value !== false && value != null) node.setAttribute(name, value);
    }
    node.append(...children.filter((child) => child != null));
    return node;
}

/** One of the shapes at the top of index.html: `icon-…` or `face-…`. */
export function shape(name, className) {
    const node = document.createElementNS(SVG, 'svg');
    node.setAttribute('class', className);
    node.setAttribute('aria-hidden', 'true');
    const use = document.createElementNS(SVG, 'use');
    use.setAttribute('href', `#${name}`);
    node.append(use);
    return node;
}

const unique = (all) => [...new Set(all)];
const listed = (names) => (names.length < 2 ? names.join() : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`);

// A redraw between press and release would remove the button being clicked, so redraws wait for the release.
document.addEventListener('pointerdown', (event) => {
    if (event.button !== 0) return;
    pointerUp = new Promise((done) => {
        const release = () => setTimeout(done, 0);
        document.addEventListener('pointerup', release, { once: true });
        document.addEventListener('pointercancel', release, { once: true });
    });
}, true);

// The rest of a double click would land on whatever button the first click brought there.
document.addEventListener('click', (event) => {
    if (event.detail > 1 && event.target.closest('button')) {
        event.preventDefault();
        event.stopPropagation();
    }
}, true);

async function send(list) {
    const response = await fetch('/demo/render', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(list),
        signal: AbortSignal.timeout(ANSWER_WAIT),
    });
    const reply = await response.json();
    if (response.ok) {
        edits = list;
        view = reply;
        checked = list.length;
    } else {
        notice = reply.error || NO_ANSWER;
    }
    return response.ok;
}

function keep(edit) {
    const draft = KEPT[edit.type](view.draft, edit);
    edits = [...edits, edit];
    view = { ...view, draft, problems: [], settled: [], ready: draft.items.length > 0 };
}

/** Sends the kept edits; when the server refuses them, only the ones at fault are dropped. */
async function recheck() {
    if (await send(edits)) {
        if (notice === NO_ANSWER) notice = '';
        return;
    }
    const kept = edits.slice(checked);
    edits = edits.slice(0, checked);
    try {
        for (; kept.length; kept.shift()) await send([...edits, kept[0]]);
        await send(edits);
    } catch (error) {
        kept.forEach(keep);
        throw error;
    }
}

async function work(edit, done) {
    try {
        if (edits.length > checked) await recheck();
        // Something may have gone wrong since Ship was pressed; the redraw then shows it before the box can go.
        if (edit.type === 'ship' && (notice || !view.ready)) return;
        const before = view;
        if (await send([...edits, edit])) done?.(before);
    } catch {
        notice = NO_ANSWER;
        if (KEPT[edit.type]) keep(edit);
    }
}

/** Every press clears the message here: one not yet drawn stays, so the visitor always sees it. */
function clearRead() {
    if (notice === read) notice = read = '';
}

function change(edit, done) {
    const action = JSON.stringify(edit);
    // Nothing joins a box that is being shipped, and a repeat of the newest action is dropped while it is pending.
    if (latest?.type === 'ship' || latest?.action === action) return;
    const mine = { action, type: edit.type };
    latest = mine;
    clearRead();
    pending += 1;
    queue = queue.then(async () => {
        await work(edit, done);
        pending -= 1;
        if (latest === mine) latest = null;
        await pointerUp;
        // An earlier reply knows nothing of the ticks made since, so only the last one is drawn.
        if (!pending) draw();
    });
}

export function go(next, tab = 'pack') {
    screen = next;
    section = tab;
    clearRead();
    draw();
}

function ship() {
    change({ type: 'ship' }, () => {
        screen = 'label';
        section = 'pack';
        resume = 'find';
        const boxes = view.boxes.filter((box) => box.new).reverse();
        // The one place a shipment is announced.
        document.dispatchEvent(new CustomEvent('shipped', { detail: boxes }));
    });
}

function find(text) {
    change({ type: 'find', text }, (before) => {
        if (byId('lookup').value === text) byId('lookup').value = '';
        if (view.customers.length === before.customers.length) notice = 'Already on the list.';
    });
}

function drawFind() {
    const some = view.customers.length > 0;
    byId('lookup').placeholder = some ? 'Add another name' : 'Name or tracking number';
    byId('find').replaceChildren(shape(some ? 'icon-add' : 'icon-find', 'icon'), some ? 'Add' : 'Find');
    byId('find-notice').textContent = notice;
    byId('find-notice').hidden = !notice;
    byId('try').hidden = some;
    byId('next').hidden = !some;
    byId('customers').replaceChildren(...view.customers.map((each) => el('li', { class: 'customer' },
        el('div', { class: 'person' }, shape(`face-${each.kind}`, 'face'), el('strong', { class: 'name' }, each.name),
            el('div', { class: 'pet' }, each.pet, el('div', { class: 'soft about' }, each.about)),
            el('div', { class: 'home' }, each.address, el('div', {}, el('button', {
                type: 'button', id: `remove-${each.id}`, class: 'link', 'aria-label': `Remove ${each.name}`,
                onclick: () => change({ type: 'remove', customer: each.id }),
            }, 'Remove')))),
        el('ul', { class: 'past', 'aria-label': `Past boxes for ${each.name}` }, ...each.past.map((box) => el('li', {},
            el('span', { class: 'soft' }, box.when), el('span', {}, box.items),
            el('span', { class: 'soft' }, box.status)))))));
}

function drawWho() {
    const people = view.customers;
    const { together } = view.draft;
    const pets = people.length === 1 ? `${people[0].pet}, ${people[0].about}` : listed(people.map((each) => each.pet));
    byId('who').classList.toggle('several', people.length > 1);
    const parts = [
        el('span', { class: 'number' }, '1'),
        el('span', { class: 'faces' }, ...people.map((each) => shape(`face-${each.kind}`, 'face'))),
        el('div', { class: 'grow' }, el('strong', {}, listed(people.map((each) => each.name))),
            el('div', { class: 'soft' }, pets),
            ...unique(people.map((each) => each.address)).map((home) => el('div', { class: 'soft' }, home))),
        together.length ? el('div', { class: 'row sharing' },
            el('strong', {}, people.length === 2 ? 'Sharing one box' : `One box for ${listed(together)}`),
            el('button', {
                type: 'button', id: 'undo-together', class: 'link',
                onclick: () => change({ type: 'undo', problem: 'together' }),
            }, 'Undo')) : null,
        el('button', { type: 'button', id: 'change', class: 'link', onclick: () => go('find') }, 'Change'),
    ];
    byId('who').replaceChildren(...parts.filter(Boolean));
}

function drawProblem(problem) {
    const answer = (type, extra = {}) => change({ type, problem: problem.id, ...extra });
    const skip = problem.skip ? el('button', {
        type: 'button', id: `skip-${problem.id}`, class: 'link', onclick: () => answer('skip'),
    }, problem.skip) : null;
    const field = problem.kind === 'apartment' ? el('input', {
        id: `value-${problem.id}`, 'aria-label': 'Apartment number', placeholder: 'Apt', maxlength: 8,
        autocomplete: 'off',
    }) : null;
    return el('form', {
        class: 'message warn problem',
        onsubmit: (event) => {
            event.preventDefault();
            answer('fix', field ? { value: field.value } : {});
        },
    }, shape('icon-warn', 'big-icon'), el('div', { class: 'grow' }, el('strong', {}, problem.title),
        el('div', {}, problem.text)),
    el('div', { class: 'answers' }, skip, field,
        el('button', { id: `fix-${problem.id}`, class: 'quiet' }, problem.fix)));
}

function drawPack() {
    const { draft, problems, settled, ready } = view;
    drawWho();
    for (const { id } of START.needs) byId(`need-${id}`).setAttribute('aria-pressed', draft.need === id);
    const flagged = problems.map((problem) => problem.item);
    for (const box of document.querySelectorAll('#items input')) {
        box.checked = draft.items.includes(box.value);
        box.classList.toggle('flagged', flagged.includes(box.value));
    }
    if (document.activeElement !== byId('ticket')) byId('ticket').value = draft.ticket;

    byId('pack-notice').replaceChildren(shape('icon-warn', 'big-icon'), el('strong', {}, notice));
    byId('pack-notice').hidden = !notice;
    const typed = [...document.querySelectorAll('#findings input')].map((each) => [each.id, each.value]);
    byId('findings').replaceChildren(
        ...problems.map(drawProblem),
        ...settled.map((each) => el('div', { class: 'message settled' }, el('span', { class: 'grow' }, each.text),
            el('button', {
                type: 'button', id: `undo-${each.id}`, class: 'link',
                onclick: () => change({ type: 'undo', problem: each.id }),
            }, 'Undo'))),
        ...(ready && !settled.length && !notice ? [el('div', { class: 'message okay' }, shape('icon-ok', 'big-icon'),
            el('div', { class: 'grow' }, el('strong', {}, 'Good to go!'),
                el('div', {}, 'Nothing to fix in this box.')))] : []));
    for (const [id, value] of typed) if (byId(id)) byId(id).value = value;
    byId('empty').hidden = draft.items.length > 0;
    byId('ship').disabled = !ready;
}

function spoken() {
    if (notice) return notice;
    if (screen === 'pack') return view.ready ? 'Good to go!' : view.problems.map((problem) => problem.title).join(' ');
    if (screen !== 'find' || !view.customers.length) return '';
    return `${listed(view.customers.map((each) => each.name))} on the list.`;
}

function draw() {
    const active = document.activeElement;
    const { id } = active;
    const caret = active.matches('#findings input') ? [active.selectionStart, active.selectionEnd] : null;
    if (edits.length > checked) notice ||= NO_ANSWER;
    if (PACKING.includes(screen)) {
        read = notice;
        resume = screen;
    }
    drawFind();
    drawPack();
    for (const each of SCREENS) byId(`screen-${each}`).hidden = each !== screen;
    for (const each of ['pack', 'sheet']) {
        if (each === section) byId(`tab-${each}`).setAttribute('aria-current', 'page');
        else byId(`tab-${each}`).removeAttribute('aria-current');
    }
    byId('say').textContent = spoken();
    if (screen !== drawn) {
        drawn = screen;
        window.scrollTo(0, 0);
        byId(`${screen}-title`).focus({ preventScroll: true });
    } else if (id && document.activeElement.id !== id) {
        (byId(id) || byId(screen === 'pack' ? 'check' : `${screen}-title`)).focus({ preventScroll: true });
        if (caret) byId(id)?.setSelectionRange(...caret);
    }
}

byId('try').append(el('span', { class: 'soft' }, 'Try'), ...START.names.map(({ name, kind }) => el('button', {
    type: 'button', class: 'chip', onclick: () => find(name),
}, shape(`face-${kind}`, 'small-face'), name)));
byId('needs').append(...START.needs.map(({ id, name }) => el('button', {
    type: 'button', id: `need-${id}`, class: 'need', onclick: () => change({ type: 'need', need: id }),
}, shape(`icon-${id}`, 'need-icon'), name)));
byId('items').append(...START.groups.map((group) => el('fieldset', {}, el('legend', {}, group.name),
    ...group.items.map(({ id, name }) => el('label', {}, el('input', {
        type: 'checkbox', id: `item-${id}`, value: id, autocomplete: 'off',
        onchange: (event) => change({ type: 'tick', item: id, on: event.target.checked }),
    }), name)))));
byId('lookup-form').addEventListener('submit', (event) => {
    event.preventDefault();
    find(byId('lookup').value);
});
byId('ticket').addEventListener('change', (event) => change({ type: 'ticket', value: event.target.value }));
byId('next').addEventListener('click', () => go('pack'));
byId('ship').addEventListener('click', ship);
byId('again').addEventListener('click', () => go('find'));
byId('tab-pack').addEventListener('click', () => go(resume));
byId('tab-sheet').addEventListener('click', () => go('sheet', 'sheet'));
// Some browsers bring the old page back on Back; reload so the demo starts fresh.
window.addEventListener('pageshow', (event) => { if (event.persisted) window.location.reload(); });
draw();
