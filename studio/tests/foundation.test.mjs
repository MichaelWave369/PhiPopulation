import test from 'node:test';
import assert from 'node:assert/strict';
import {foundation, principles} from '../src/policy.ts';
test('show design limits without suggesting a live run',()=>{assert.deepEqual(foundation,{classification:'DESIGN',authority:'none',rung:'R01'}); assert.equal(principles.length,3); assert.match(principles[1][1],/Silence is not assent/)});
