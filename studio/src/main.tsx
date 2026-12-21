import React from 'react';
import {createRoot} from 'react-dom/client';
import {foundation, principles} from './policy.ts';
import './style.css';
const root = document.getElementById('root');
if (!root) throw new Error('Missing studio root');
createRoot(root).render(<main><header><p className="tag">{foundation.rung} / LOCAL FOUNDATION</p><h1>ΦPopulation</h1><p>A laboratory for worlds that don’t start with a time clock.</p><p role="status">Design only · No run started · Authority: {foundation.authority}</p></header><section aria-labelledby="constitution"><h2 id="constitution">The Constitution</h2><div className="cards">{principles.map(([title, text]) => <article key={title}><h3>{title}</h3><p>{text}</p></article>)}</div></section></main>);
