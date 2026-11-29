import { test } from 'node:test';
import assert from 'node:assert/strict';
import { contextFromSelection, savePlotContext, loadPlotContext, deletePlotContext } from '../apps/web/plot-context.js';

test('validated polygon persists and can be removed', () => {
  const values = new Map();
  const storage = {setItem: (k,v) => values.set(k,v), getItem: k => values.get(k) ?? null, removeItem: k => values.delete(k)};
  const selection = {status:'ok', selectionId:'sel_1', geometry:{type:'Polygon',coordinates:[]}, centroid:[88,24], bbox:[88,24,88.1,24.1], areaHectares:2};
  const context = contextFromSelection(selection, '  Home field  ');
  savePlotContext(context, storage);
  assert.equal(loadPlotContext(storage).name, 'Home field');
  deletePlotContext(storage);
  assert.equal(loadPlotContext(storage), null);
});

test('refused or point selections cannot become plot contexts', () => {
  assert.throws(() => contextFromSelection({status:'refused'}));
  assert.throws(() => contextFromSelection({status:'ok', geometry:{type:'Point'}, centroid:[0,0], areaHectares:1}));
});
