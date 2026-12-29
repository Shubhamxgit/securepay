import test from "node:test";
import assert from "node:assert/strict";
import {money} from "../src/main/resources/static/wallet.mjs";
test("INR formatting",()=>assert.match(money(1234.5),/1,234.50/));
test("zero balance formatting",()=>assert.match(money(0),/0.00/));
