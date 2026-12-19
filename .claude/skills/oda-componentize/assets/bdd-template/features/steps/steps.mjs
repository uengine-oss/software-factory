import { Given, When, Then, Before, setDefaultTimeout } from '@cucumber/cucumber';
import { execSync } from 'node:child_process';
import { expect } from 'chai';

setDefaultTimeout(60 * 1000);

// All configuration via env so the same steps work for any component.
const NS = process.env.COMPONENT_NAMESPACE || 'components';
const COMPONENT = process.env.COMPONENT_NAME || 'myrelease-mycomponent';
const CORE_API = process.env.CORE_API || `${COMPONENT}-mycoreapi`;        // ExposedAPI resource name
const METRICS_API = process.env.METRICS_API || `${COMPONENT}-metrics`;
const BASE_URL = process.env.BASE_URL || `http://localhost:18080/${COMPONENT}`;
const CORE_PATH = process.env.CORE_PATH || '/tmf-api/productOrderingManagement/v4/productOrder';
const METRICS_PATH = process.env.METRICS_PATH || '/metrics';

function kj(args) {
  return JSON.parse(execSync(`kubectl ${args} -o json`, { encoding: 'utf8' }));
}

let world;
Before(function () { world = {}; });

Given('the ODA Canvas has the component installed', function () {
  const comp = kj(`get component ${COMPONENT} -n ${NS}`);
  expect(comp.metadata.name).to.equal(COMPONENT);
});

When('I read the component deployment status', function () {
  const comp = kj(`get component ${COMPONENT} -n ${NS}`);
  world.status = comp.status?.['summary/status']?.deployment_status ?? comp.status?.deployment_status;
});
Then('the deployment status should be {string}', function (s) {
  expect(world.status).to.equal(s);
});

function ready(apiName) {
  const api = kj(`get exposedapi ${apiName} -n ${NS}`);
  return api.status?.implementation?.ready;
}
Then('the core ExposedAPI should be implementation ready', function () {
  expect(ready(CORE_API), `${CORE_API} ready`).to.equal(true);
});
Then('the management ExposedAPI should be implementation ready', function () {
  expect(ready(METRICS_API), `${METRICS_API} ready`).to.equal(true);
});

When('I read the identityConfig of the component', function () {
  const ic = kj(`get identityconfig ${COMPONENT} -n ${NS}`);
  world.ic = ic.status?.identityConfig ?? {};
});
Then('the identity provider should be {string}', function (p) {
  expect(world.ic.identityProvider).to.equal(p);
});
Then('the security listener should be registered', function () {
  expect(world.ic.listenerRegistered).to.equal(true);
});

When('I GET the core API path', async function () {
  world.res = await fetch(`${BASE_URL}${CORE_PATH}`);
});
When('I GET the metrics path', async function () {
  world.res = await fetch(`${BASE_URL}${METRICS_PATH}`);
});
Then('the response status should be {int}', function (code) {
  expect(world.res.status).to.equal(code);
});
