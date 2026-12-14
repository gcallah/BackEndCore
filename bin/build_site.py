#!/usr/bin/env python3
"""
Build the BackEndCore documentation site into docs/ (served by GitHub Pages).

Each package gets a page: a hand-written overview (PACKAGES below) followed by
module, class and function listings pulled from the code's own docstrings, so
re-running `make site` keeps the listings current.

Run from the repo root:  python3 bin/build_site.py
"""
import ast
import html
import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'backendcore')
OUT = os.path.join(ROOT, 'docs')
SITE_SRC = os.path.join(ROOT, 'docs-src')
REPO_URL = 'https://github.com/gcallah/BackEndCore'
AUTHOR = 'Gene Callahan'
AUTHOR_URL = 'https://gcallah.github.io/'

# Page order, slug, package dir, title, one-line summary, overview HTML.
PACKAGES = [
    ('api', 'api', 'api — the Flask REST API',
     'Flask-RESTX namespaces exposing users, security and site text over HTTP.',
     """
<p>This package builds the HTTP layer with
<a href="https://flask-restx.readthedocs.io/">Flask-RESTX</a>. Each module
defines a <code>Namespace</code> of resources. <code>api/__init__.py</code>
gathers the namespaces into one <code>Api</code> object, which
<code>endpoints.py</code> attaches to a Flask <code>app</code>. That app is the
dev/test server that <code>local.sh</code> and the Paradev <em>Run</em> button
start.</p>

<h3>Routes served by the test server</h3>
<table>
<thead><tr><th>Method</th><th>Path</th><th>Purpose</th></tr></thead>
<tbody>
<tr><td>GET, POST</td><td><code>/hello</code></td><td>Health check: returns <code>{"message": "Hello, World!"}</code>.</td></tr>
<tr><td>GET</td><td><code>/Endpoints/read</code></td><td>Lists every route and its documentation.</td></tr>
<tr><td>GET</td><td><code>/Endpoints/map</code></td><td>Maps friendly names to endpoint URLs for front ends.</td></tr>
<tr><td>POST</td><td><code>/UserData/signup</code></td><td>Creates a user and returns an auth key. 400 without email or password; 409 if the user exists.</td></tr>
<tr><td>POST</td><td><code>/UserData/login</code></td><td>Logs in and returns an auth key.</td></tr>
<tr><td>GET</td><td><code>/UserData/pw_reset_token/&lt;email&gt;</code></td><td>Emails a password-reset link if the email has an account; the answer is the same either way. <code>?test=1</code> asks for a link to the test front end; it is ignored unless the server sets <code>ALLOW_TEST_RESET_URL=1</code>.</td></tr>
<tr><td>PATCH</td><td><code>/UserData/reset_pw</code></td><td>Resets a password with a valid token. 406 for a blank password or a bad or expired token.</td></tr>
<tr><td>GET</td><td><code>/UserData/valid_key</code></td><td>Returns 200 if the auth-key header is valid, 401 otherwise.</td></tr>
<tr><td>GET</td><td><code>/UserData/&lt;user_id&gt;</code></td><td>Checks whether a user exists. Needs that user's own auth key, or one the <code>read_users</code> protocol permits to read; anyone else gets 403 whether or not the user exists.</td></tr>
<tr><td>DELETE</td><td><code>/UserData/&lt;user_id&gt;</code></td><td>Deletes a user. Needs that user's own auth key, or a key the <code>delete_users</code> security protocol permits to delete. 401 without a known key; 403 otherwise.</td></tr>
<tr><td>POST</td><td><code>/UserData/contact</code></td><td>Stores a contact request and emails it to the address in <code>SALES_EMAIL</code>. 406 if email, subject or message is missing.</td></tr>
<tr><td>GET</td><td><code>/UserData/contact/form</code></td><td>Describes the contact form.</td></tr>
<tr><td>GET</td><td><code>/UserData/contact/read</code></td><td>Lists stored contact requests, oldest first. Requires an auth key that the <code>read_contacts</code> security protocol permits to read; otherwise 403.</td></tr>
<tr><td>GET</td><td><code>/SecurityManager/retrieve/&lt;protocol&gt;</code></td><td>Fetches a security protocol as JSON, without its secrets (pass phrase, API keys, codes). Needs a key the <code>manage_protocols</code> protocol permits to read; 401 without a known key, 403 otherwise.</td></tr>
<tr><td>GET</td><td><code>/SecurityManager/isPermitted/&lt;protocol&gt;/&lt;action&gt;/&lt;user&gt;</code></td><td>Asks whether the caller may perform an action under a protocol. Needs an auth key, and <code>&lt;user&gt;</code> must be the caller; an unknown protocol answers <code>false</code>.</td></tr>
<tr><td>GET</td><td><code>/Text/fields</code></td><td>Describes the fields of a text record.</td></tr>
<tr><td>GET</td><td><code>/Text/form</code></td><td>Describes the form for adding, querying or updating text.</td></tr>
<tr><td>GET</td><td><code>/Text/read</code></td><td>Returns all text blocks as a dict keyed by title.</td></tr>
<tr><td>PUT</td><td><code>/Text/update/&lt;title&gt;</code></td><td>Creates or replaces a text block. The <code>edit_text</code> security protocol must permit the update.</td></tr>
<tr><td>DELETE</td><td><code>/Text/delete/&lt;title&gt;</code></td><td>Deletes a text block. The <code>edit_text</code> security protocol must permit the delete.</td></tr>
<tr><td>GET</td><td><code>/swagger.json</code>, <code>/</code></td><td>OpenAPI spec and Swagger UI.</td></tr>
</tbody>
</table>
<p>Routes answer with a 4xx code only for the errors listed. Anything
unexpected, such as the database being down or a server setting missing,
is a 500 whose message reveals nothing; the server logs the real cause.</p>

<p class="note"><code>api/common.py</code> holds request helpers (argument
parsing and reading the auth key from headers) that every namespace shares.</p>

<h3>Running it</h3>
<pre>./local.sh          # remote MongoDB, port 8000
./all_local.sh      # local MongoDB
DATABASE=sqlite_mem ./local.sh   # in-memory SQLite, no Mongo needed</pre>
"""),
    ('common', 'common', 'common — shared utilities',
     'Constants, client configuration, hashing, validation and date/time formatting.',
     """
<p>Small, dependency-light helpers that the rest of the package imports.</p>
<ul>
<li><strong>clients.py</strong>: BackEndCore serves several client
applications. The <code>CLIENT_CODE</code> environment variable picks one
(<code>CAT</code>, <code>DMM</code> (the default), <code>MFC</code> or
<code>TUG</code>). The client code sets which database holds
users and security protocols. Contact-form email goes to the address in
the <code>SALES_EMAIL</code> environment variable.</li>
<li><strong>time_fmts.py</strong>: the largest module here. It covers date
validation, period arithmetic (beginning of period, conversion factors between
frequencies, quarters), weekday maths, and ISO 8601 / RFC 3339 conversion,
including JavaScript's <code>Z</code> suffix.</li>
<li><strong>valid.py</strong>: generic validation for URLs, emails and
numbers.</li>
<li><strong>hashing.py</strong>: salted string hashing, used for passwords and
tokens.</li>
<li><strong>constants.py</strong>, <strong>names.py</strong>,
<strong>urls.py</strong>: shared names. <code>OUR_NAME</code>,
<code>FRONTEND_BASE_URL</code> and <code>TEST_FRONTEND_URL</code> can be
overridden from the environment. Reset links go to the test front end only
on servers that set <code>ALLOW_TEST_RESET_URL=1</code>.</li>
</ul>
"""),
    ('data', 'data', 'data — database access and caching',
     'One database API over MongoDB and SQL, plus cached collections and field/form helpers.',
     """
<p>This is the data layer. Application code calls
<code>backendcore.data.db_connect</code> and never talks to a specific database.
<code>db_connect</code> sends each call to the back end named by the
<code>DATABASE</code> environment variable:</p>
<table>
<thead><tr><th><code>DATABASE</code></th><th>Back end</th></tr></thead>
<tbody>
<tr><td><code>MongoDB</code> (default)</td><td><code>databases/mongo_connect.py</code>. Uses Atlas unless <code>LOCAL_MONGO=1</code>.</td></tr>
<tr><td><code>sqlite</code></td><td><code>databases/sql_connect.py</code>, with a file at <code>$SQLITE_LOC/$SQL_DB_NM</code>.</td></tr>
<tr><td><code>sqlite_mem</code></td><td>The same SQL back end in memory. Handy for tests and local work without MongoDB.</td></tr>
</tbody>
</table>
<p>Decorate functions that touch the database with <code>@needs_db</code>,
which connects on first use. With <code>TEST_DB=1</code> every database
name gets a <code>test_</code> prefix (MongoDB <code>userDB</code> becomes
<code>test_userDB</code>; the SQLite file becomes <code>test_sql.db</code>), so
tests never touch application data. Every pytest run turns it on, via
<code>backendcore/conftest.py</code>, whether or not it is started by
<code>make</code>.</p>
<ul>
<li><strong>caching.py</strong>: <code>DataCollection</code> is an in-memory
cache over one collection. It loads lazily, fetches by key or field value,
supplies pick-list choices, and passes add, update and delete through to the
database. The <code>@needs_cache</code> decorator registers a cache when it is
first used.</li>
<li><strong>query.py</strong>: functional helpers over lists of records:
list-to-dict conversion (single or combined keys), regex search and choices.</li>
<li><strong>fields.py</strong>: reads field-description dicts (display names,
choices, and range fields with low and high values).</li>
<li><strong>form_filler.py</strong>: fills in a form interactively from a
notebook or the command line.</li>
<li><strong>entity.py</strong>: building blocks for a simple data entity:
<code>Entity</code> (cached CRUD over one collection, keyed by one field),
<code>FieldSet</code> and <code>Form</code>. <code>templates</code> and
<code>text</code> are built from them.</li>
<li><strong>map.py</strong>: immutable code-to-meaning maps
(<code>Map</code>) and two-way maps (<code>BiMap</code>).</li>
<li><strong>to_json.py</strong>: turns any object in the system into JSON,
calling nested <code>to_json()</code> methods and lifting
<code>OTHER_FLDS</code>.</li>
</ul>
<p>See also <a href="databases.html">data/databases</a> for the drivers.</p>
"""),
    ('databases', 'data/databases', 'data/databases — database drivers',
     'MongoDB and SQLAlchemy/SQLite drivers that share one interface.',
     """
<p>These are the two drivers that <code>db_connect</code> chooses between. Both
expose the same methods (<code>read</code>, <code>read_one</code>,
<code>select</code>, <code>create</code>, <code>update</code>,
<code>upsert</code>, <code>delete</code>, <code>append_to_list</code>,
<code>rename</code> and the rest), so callers stay database-agnostic.</p>
<ul>
<li><strong>mongo_connect.py</strong>: <code>MongoDB</code> wraps
<code>pymongo</code>. Credentials and tuning come from the environment
(<code>MONGO_USER_NM</code>, <code>MONGO_PASSWD</code>,
<code>MONGO_HOST</code>, <code>MONGO_CONN_TIMEOUT</code> and others).
Connections retry a bounded number of times.</li>
<li><strong>sql_connect.py</strong>: <code>SqlDB</code> imitates Mongo's
document model on SQLAlchemy. It creates tables from the first document it
sees, adds columns as new fields appear, turns Mongo-style filters into
<code>WHERE</code> clauses, and stores lists and nested dicts as JSON. That
storage is what lets <code>append_to_list</code> and
<code>delete_from_list</code> (Mongo's <code>$push</code> and
<code>$pull</code>) work.</li>
<li><strong>common.py</strong>: <code>DeleteReturn</code> and
<code>UpdateReturn</code>, which give both drivers the same result objects.</li>
</ul>
"""),
    ('emailer', 'emailer', 'emailer — outgoing email',
     'SendGrid and SMTP senders, password-reset mail and the contact form.',
     """
<ul>
<li><strong>api_send.py</strong>: sends mail, with optional attachments,
through SendGrid (<code>SENDGRID_API_KEY</code>).</li>
<li><strong>smtp_send.py</strong>: sends HTML mail over SMTP, for clients
without SendGrid.</li>
<li><strong>pw_reset.py</strong>: builds and sends the password-reset link
email. <code>MAIL_METHOD</code> chooses <code>api</code> or <code>smtp</code>,
and the link points at <code>FRONTEND_BASE_URL</code>.</li>
<li><strong>contact.py</strong> and <strong>contact_form.py</strong>: the
contact form. Each request is first stored in the client's database
(collection <code>contact_requests</code>: email, subject, message, project
and a UTC <code>received</code> time; <code>fetch_contacts()</code> reads them
back, with <code>received</code> as an ISO UTC string ending in <code>Z</code>),
then emailed to <code>SALES_EMAIL</code>. A failed store is logged and
the email still goes; with no <code>SALES_EMAIL</code> the send is skipped
with a logged warning.</li>
<li><strong>user_email.py</strong>: normalizes email addresses, since they're
treated as case-insensitive.</li>
</ul>
"""),
    ('env', 'env', 'env — environment flags',
     'Helpers for reading on/off flags from environment variables.',
     """
<p><code>is_flag_on(var)</code> treats an environment variable as a boolean.
Unset, empty and <code>0</code> count as off. <code>is_cicd_env()</code> uses
it to detect CI (the <code>CI</code> variable).</p>
"""),
    ('security', 'security', 'security — authentication and authorization',
     'Passwords, auth keys, API keys and named security protocols.',
     """
<ul>
<li><strong>password.py</strong>: checks salted password hashes and creates
and redeems password-reset tokens.</li>
<li><strong>auth_key.py</strong>: per-user session keys ("stay logged in").
It generates and stores keys, checks for expiry (<code>AUTH_KEY_TTL</code>,
set in <code>settings.py</code>), and looks up users by key.</li>
<li><strong>api_key.py</strong>: a simple in-memory registry of API keys.</li>
<li><strong>feature_password.py</strong>: per-feature pass phrases with expiry
dates, stored only as hashes. <code>hash_stored_passwords()</code> migrates
records saved as plain text by older versions.</li>
<li><strong>secret_hash.py</strong>: hashing for stored secrets. Secrets people
choose (pass phrases, feature passwords) use PBKDF2-SHA256 with 600,000
iterations; long random ones (API keys, codes) a salted SHA-256. Checks are
constant-time, and plain text never matches.</li>
<li><strong>sec_manager.py</strong>: the security manager. A
<code>SecProtocol</code> has a unique name and maps each action
(<code>create</code>, <code>read</code>, <code>update</code>,
<code>delete</code>) to an <code>ActionChecks</code>. The checks say which of
auth key, API key, pass phrase, user list and valid codes the action requires.
Protocols live in the client's database (collection
<code>security_protocols</code>), with their pass phrase, API keys and codes
stored only as hashes; <code>hash_stored_secrets()</code> migrates protocols
saved as plain text by older versions. <code>is_permitted()</code> is the single
question application code asks: it returns <code>False</code> for any ordinary
refusal (unknown protocol, missing or expired credentials) and raises
<code>ValueError</code> only for an action that isn't <code>create</code>,
<code>read</code>, <code>update</code> or <code>delete</code>. Each process caches the protocols and re-reads
them once they are older than <code>PROTOCOL_CACHE_SECONDS</code> (default 60;
0 re-reads on every check), and at once after it changes a stored protocol
itself, so changes take effect without a restart.</li>
<li><strong>settings.py</strong>, <strong>utils.py</strong>,
<strong>constants.py</strong>: TTLs (<code>AUTH_KEY_TTL</code>,
<code>PW_RESET_TOK_TTL</code>, in minutes), salt generation and UTC time
helpers.</li>
</ul>
"""),
    ('templates', 'templates', 'templates — template data entity',
     'A cached data entity for templates, with field definitions and a query form.',
     """
<p>This is a complete small data entity, and it doubles as the pattern for
adding new ones. Each entity has three modules:</p>
<ul>
<li><strong>fields.py</strong>: field descriptions (names, display
names, types), wrapped in a <code>FieldSet</code>.</li>
<li><strong>form.py</strong>: a query form built from those fields, wrapped
in a <code>Form</code>; also used to describe the API in Swagger.</li>
<li><strong>query.py</strong>: CRUD functions from an <code>Entity</code>,
configured with the database, collection and key field.</li>
</ul>
<p>The three helper classes live in <a href="data.html">data/entity.py</a>,
so a new entity is mostly configuration. <a href="text.html">text</a>
follows the same pattern.</p>
"""),
    ('text', 'text', 'text — editable site text',
     'Site text blocks keyed by title, edited through the API.',
     """
<p>This entity stores text blocks that a front end shows and editors update,
such as "About" and help pages. Records are keyed by title, and updates record
the editor. It follows the same <code>fields</code> / <code>form</code> /
<code>query</code> pattern as <a href="templates.html">templates</a>.
<code>api/text.py</code> exposes it over HTTP under <code>/Text</code> (see <a href="api.html">api</a>).</p>
"""),
    ('users', 'users', 'users — user accounts',
     'User records, sign-up, login, edit groups and report recipients.',
     """
<ul>
<li><strong>query.py</strong>: the user store (collection <code>users</code>
in the client's database). It handles create, delete and exists checks, login
history, auth-key and password-reset fields, report recipients and
payment-provider IDs. At present a user's ID is their email address.</li>
<li><strong>signup.py</strong>: validates and creates a user with a salted,
hashed password.</li>
<li><strong>login.py</strong>: checks credentials and returns an auth
key.</li>
<li><strong>edit_groups.py</strong>: named groups of users allowed to edit
shared resources.</li>
</ul>
"""),
]

TOP_LEVEL = """
<p><strong>BackEndCore</strong> is the shared Python back-end library behind
DataMixMaster and related client applications. It provides a single data layer
that runs on MongoDB or SQL, user accounts and authentication, a configurable
security-protocol manager, outgoing email, and a Flask-RESTX API that exposes
them. Applications install it as a package (<code>pip install</code> from this
repo; see <code>setup.py</code>) and build their own endpoints on top.</p>
"""

GETTING_STARTED = """
<pre>python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
make all_tests        # flake8 + pytest for every package (MongoDB by default;
                      #   DATABASE=sqlite_mem make all_tests uses in-memory SQLite)
./local.sh            # dev API server on http://127.0.0.1:8000</pre>
<p>Configuration is entirely through environment variables. The main ones are
<code>DATABASE</code>, <code>LOCAL_MONGO</code>, <code>CLIENT_CODE</code>,
<code>MONGO_PASSWD</code>, <code>SENDGRID_API_KEY</code>,
<code>MAIL_METHOD</code>, <code>SALES_EMAIL</code> and <code>FRONTEND_BASE_URL</code>. Each package page
lists the ones it reads.</p>
"""


def esc(s):
    return html.escape(s or '', quote=False)


def first_para(doc):
    """The first paragraph of a docstring, minus numpy-style sections."""
    if not doc:
        return ''
    para = re.split(r'\n\s*\n', doc.strip())[0]
    para = re.split(r'\n\s*(Parameters|Returns)\s*\n', para)[0]
    return ' '.join(para.split())


def sig(fn):
    a = fn.args
    names = [x.arg for x in a.posonlyargs + a.args]
    if names and names[0] in ('self', 'cls'):
        names = names[1:]
    if a.vararg:
        names.append('*' + a.vararg.arg)
    names += [x.arg for x in a.kwonlyargs]
    if a.kwarg:
        names.append('**' + a.kwarg.arg)
    return f"{fn.name}({', '.join(names)})"


def is_public(name):
    return not name.startswith('_')


def describe_module(path):
    with open(path) as f:
        tree = ast.parse(f.read())
    items = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and is_public(node.name) \
                and node.name != 'main':
            items.append(('def', sig(node), first_para(ast.get_docstring(node)), []))
        elif isinstance(node, ast.ClassDef) and is_public(node.name):
            methods = [
                (sig(m), first_para(ast.get_docstring(m)))
                for m in node.body
                if isinstance(m, ast.FunctionDef) and is_public(m.name)
            ]
            items.append(('class', node.name, first_para(ast.get_docstring(node)),
                          methods))
    return first_para(ast.get_docstring(tree)), items


def count_tests(pkg_dir):
    tdir = os.path.join(pkg_dir, 'tests')
    if not os.path.isdir(tdir):
        return 0, 0
    files = [f for f in os.listdir(tdir) if f.startswith('test_') and f.endswith('.py')]
    n = 0
    for f in files:
        with open(os.path.join(tdir, f)) as fh:
            n += len(re.findall(r'^\s*def test_', fh.read(), re.M))
    return len(files), n


def module_files(pkg_dir):
    return sorted(
        f for f in os.listdir(pkg_dir)
        if f.endswith('.py') and f != '__init__.py' or
        (f == '__init__.py' and os.path.getsize(os.path.join(pkg_dir, f)) > 0)
    )


def render_reference(pkg_rel):
    pkg_dir = os.path.join(SRC, pkg_rel)
    out = ['<h2 id="reference">Module reference</h2>']
    for fname in module_files(pkg_dir):
        rel = f'backendcore/{pkg_rel}/{fname}'
        doc, items = describe_module(os.path.join(pkg_dir, fname))
        out.append(f'<section class="module" id="{fname[:-3]}">')
        out.append(f'<h3><a href="{REPO_URL}/blob/main/{rel}">{esc(fname)}</a></h3>')
        if doc:
            out.append(f'<p class="moddoc">{esc(doc)}</p>')
        if not items:
            out.append('<p class="empty">Constants only.</p>')
        else:
            out.append('<dl>')
            for kind, name, idoc, methods in items:
                out.append(f'<dt><span class="kind">{kind}</span> <code>{esc(name)}</code></dt>')
                out.append(f'<dd>{esc(idoc)}' if idoc else '<dd>')
                if methods:
                    out.append('<ul class="methods">')
                    for mname, mdoc in methods:
                        tail = f' — {esc(mdoc)}' if mdoc else ''
                        out.append(f'<li><code>.{esc(mname)}</code>{tail}</li>')
                    out.append('</ul>')
                out.append('</dd>')
            out.append('</dl>')
        out.append('</section>')
    return '\n'.join(out)


def nav(current):
    links = [('index', 'Overview')] + [(slug, pkg) for slug, pkg, *_ in PACKAGES]
    parts = []
    for slug, label in links:
        cls = ' class="current"' if slug == current else ''
        parts.append(f'<a href="{slug}.html"{cls}>{esc(label)}</a>')
    return '<nav>' + '\n'.join(parts) + '</nav>'


def page(slug, title, body):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · BackEndCore</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header>
<a class="brand" href="index.html">BackEndCore</a>
<a class="repo" href="{REPO_URL}">GitHub</a>
</header>
<div class="layout">
{nav(slug)}
<main>
{body}
</main>
</div>
<footer>
<p>BackEndCore by <a href="{AUTHOR_URL}">{AUTHOR}</a> ·
<a href="{REPO_URL}">source on GitHub</a> ·
generated from the code by <code>bin/build_site.py</code></p>
</footer>
</body>
</html>
"""


def build_index():
    rows = []
    for slug, pkg, title, summary, _ in PACKAGES:
        pkg_dir = os.path.join(SRC, pkg)
        nmods = len(module_files(pkg_dir))
        nfiles, ntests = count_tests(pkg_dir)
        rows.append(
            f'<tr><td><a href="{slug}.html"><code>{esc(pkg)}</code></a></td>'
            f'<td>{esc(summary)}</td><td class="num">{nmods}</td>'
            f'<td class="num">{ntests}</td></tr>'
        )
    body = f"""
<h1>BackEndCore</h1>
<p class="lede">Core back-end code for DataMixMaster's services.</p>
{TOP_LEVEL}
<h2>Packages</h2>
<table class="packages">
<thead><tr><th>Package</th><th>What it does</th><th class="num">Modules</th><th class="num">Tests</th></tr></thead>
<tbody>
{''.join(rows)}
</tbody>
</table>
<h2>How the pieces fit</h2>
<pre class="diagram">  api  (Flask-RESTX endpoints)
   │
   ├── users ─────── security (passwords, auth keys, protocols)
   │     │                │
   ├── text, templates    ├── emailer (password reset, contact)
   │     │                │
   └─────┴──── data (db_connect, DataCollection caches)
                    │
              data/databases (MongoDB | SQLite)
   common, env: used everywhere</pre>
<h2>Getting started</h2>
{GETTING_STARTED}
"""
    return page('index', 'Overview', body)


def build_package(slug, pkg, title, summary, overview):
    nfiles, ntests = count_tests(os.path.join(SRC, pkg))
    tests = (f'<p class="tests">Tests: {ntests} test functions in {nfiles} files under '
             f'<a href="{REPO_URL}/tree/main/backendcore/{pkg}/tests"><code>'
             f'backendcore/{pkg}/tests/</code></a>. Run them with <code>make tests</code> '
             f'in that directory.</p>') if nfiles else ''
    body = f"""
<h1>{esc(title)}</h1>
<p class="lede">{esc(summary)}</p>
<p class="path"><a href="{REPO_URL}/tree/main/backendcore/{pkg}"><code>backendcore/{pkg}/</code></a></p>
<h2>Overview</h2>
{overview}
{tests}
{render_reference(pkg)}
"""
    return page(slug, title, body)


def main():
    os.makedirs(OUT, exist_ok=True)
    shutil.copy(os.path.join(SITE_SRC, 'style.css'), os.path.join(OUT, 'style.css'))
    open(os.path.join(OUT, '.nojekyll'), 'w').close()
    with open(os.path.join(OUT, 'index.html'), 'w') as f:
        f.write(build_index())
    for entry in PACKAGES:
        with open(os.path.join(OUT, f'{entry[0]}.html'), 'w') as f:
            f.write(build_package(*entry))
    print(f'Wrote {len(PACKAGES) + 1} pages to {os.path.relpath(OUT, ROOT)}/')


if __name__ == '__main__':
    main()
