// Usage: node pglite_server.mjs <port>. In-memory Postgres (PGlite) over the wire protocol, for pytest.
import {PGlite} from '@electric-sql/pglite';
import {PGLiteSocketServer} from '@electric-sql/pglite-socket';
const db = new PGlite();
await db.waitReady;
const s = new PGLiteSocketServer({db, port: Number(process.argv[2]), host: '127.0.0.1', maxConnections: 20});
await s.start();
console.log('READY');
// A test run that is killed cannot stop this server: leave when it is gone.
const parent = process.ppid;
setInterval(() => { try { process.kill(parent, 0); if (process.ppid !== parent) process.exit(); } catch { process.exit(); } }, 2000);
