import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = path => readFileSync(new URL(`../${path}`, import.meta.url), 'utf8');

test('editorial router exposes all four top-bar destinations and real experience route', () => {
  const html = read('apps/web/explore.html');
  const router = read('apps/web/editorial-router.js');
  for (const route of ['challenge','how-it-works','field-stories','evidence']) {
    assert.match(html, new RegExp(`data-route="${route}"`));
    assert.match(router, new RegExp(`["']?${route.replace('-','\\-')}`));
  }
  assert.match(router, /destination==='experience'\)\{location\.assign\('plot\.html'\)/);
});

test('primary journey opens the global Command Center while preserving the Barind demo', () => {
  const home = read('apps/web/index.html');
  const app = read('apps/web/app.js');
  const explore = read('apps/web/explore.html');
  const planner = read('apps/web/planner.html');
  const plot = read('apps/web/plot.html');
  assert.match(home, /class="nav-glass experience-link" href="plot\.html"/);
  assert.match(home, /class="glass-link" href="plot\.html">Experience ORBITILL/);
  assert.match(app, /rootshift-footer a'\)\?\.setAttribute\('href', 'planner\.html'\)/);
  assert.match(app, /evidence-button'\)\?\.setAttribute\('href', 'explore\.html#evidence'\)/);
  assert.match(explore, /class="nav-glass experience-link" href="plot\.html"/);
  assert.match(planner, /href="plot\.html">Command Center/);
  assert.match(plot, /href="planner\.html">Barind research demo/);
});

test('How It Works names all eight ORBITILL technologies', () => {
  const router = read('apps/web/editorial-router.js');
  for (const name of ['TerraLens','EarthSync','SoilBrain','AquaSense','RootShift','FutureFields','EvidenceLayer','FieldPilot']) {
    assert.match(router, new RegExp(name));
  }
});

test('audited status language distinguishes integrated and unavailable capabilities', () => {
  const router = read('apps/web/editorial-router.js');
  assert.match(router, /NASA POWER/);
  assert.match(router, /verified offline/);
  assert.match(router, /TerraLens:'Integrated region explorer; 175 routing, geometry, API and provenance tests pass/);
  assert.match(router, /bounded scientific tool calls/);
});

test('guided tour covers the current plot Command Center and bounded FieldPilot flow', () => {
  const plot = read('apps/web/plot.html');
  const guide = read('apps/web/orbitill-guide.js');
  assert.match(plot, /orbitill-guide\.css/);
  assert.match(plot, /orbitill-guide\.js/);
  assert.match(guide, /plot:'\/plot\.html'/);
  for (const anchor of ['#onboarding','#overview','#briefing-anchor','#crops','#soil','#fieldpilot','#terralens-link','#evidence']) {
    assert.match(guide, new RegExp(anchor.replace('#', '\\#')));
  }
  assert.match(guide, /Check again/);
  assert.match(guide, /invite\.hidden=true/);
  assert.match(guide, /#dashboard:not\(\[hidden\]\)/);
  assert.match(guide, /secure backend configuration/);
});

test('plot workspace keeps the Command Center summary separate from module navigation', () => {
  const plot = read('apps/web/plot.html');
  const fieldpilot = read('apps/web/fieldpilot.js');
  for (const name of ['Command Center','FieldPilot','EarthSync','SoilBrain','AquaSense','TerraLens','RootShift','FutureFields','EvidenceLayer']) {
    assert.match(plot, new RegExp(`>${name}(?:<|&|\\s)`));
  }
  assert.doesNotMatch(plot, /<a href="#briefing-anchor">Today &amp; tomorrow<\/a>/);
  assert.match(plot, /id="command-center-overview"[\s\S]*id="conditions"[\s\S]*id="tomorrow"[\s\S]*id="checks"[\s\S]*id="fieldpilot"[\s\S]*id="fieldpilot-mount"/);
  assert.match(fieldpilot, /orbitill\.fieldpilot\.v2\./);
  assert.match(fieldpilot, /cleanAssistantText/);
  assert.match(fieldpilot, /assistantAnswerNode/);
});
