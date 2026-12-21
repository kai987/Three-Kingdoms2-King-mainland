import config from '../browser-tests/playwright.config.mjs';
import scopes from '../browser-tests/scope.cjs';

// The opening inventory is a separate axis from fixed-scenario checks. The
// regular scoped grep would otherwise mask e.g. the stale-API catalog case.
// The CLI intersects this registered inventory with the exact weighted bin.
export default {...config, grep: scopes.loadBrowserScope({planPath: null}).grep};
