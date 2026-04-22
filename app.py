import os, uuid, json
from flask import Flask, request, jsonify, send_from_directory, render_template_string
from flask_cors import CORS
from werkzeug.utils import secure_filename
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor
import urllib.parse

app = Flask(__name__)
CORS(app)

BASE       = os.path.dirname(__file__)
UPLOAD_DIR = os.path.join(BASE, 'uploads')
STATIC_DIR = os.path.join(BASE, 'static')

for d in [UPLOAD_DIR+'/images', UPLOAD_DIR+'/videos', STATIC_DIR]:
    os.makedirs(d, exist_ok=True)

app.config['MAX_CONTENT_LENGTH'] = 150 * 1024 * 1024

# ── DATABASE ──────────────────────────────────────────────────────────────────
DATABASE_URL = os.environ.get('DATABASE_URL', '')

def get_db():
    if DATABASE_URL:
        url = urllib.parse.urlparse(DATABASE_URL)
        conn = psycopg2.connect(
            host=url.hostname, port=url.port or 5432,
            database=url.path[1:], user=url.username, password=url.password,
            sslmode='require'
        )
    else:
        # SQLite fallback for local dev
        import sqlite3
        conn = sqlite3.connect('gamevault.db', check_same_thread=False)
        conn.row_factory = sqlite3.Row
    return conn

def is_pg():
    return bool(DATABASE_URL)

def init_db():
    conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'

    cur.execute('''CREATE TABLE IF NOT EXISTS products (
        id SERIAL PRIMARY KEY,
        game TEXT NOT NULL DEFAULT 'freefire',
        type TEXT NOT NULL DEFAULT 'id',
        title TEXT NOT NULL,
        price INTEGER DEFAULT 0,
        original_price INTEGER DEFAULT 0,
        level TEXT DEFAULT '',
        rank TEXT DEFAULT '',
        skins TEXT DEFAULT '',
        elite_pass BOOLEAN DEFAULT FALSE,
        seller TEXT DEFAULT '',
        seller_rating TEXT DEFAULT '4.5',
        views INTEGER DEFAULT 0,
        badge TEXT DEFAULT '',
        images TEXT DEFAULT '[]',
        video_url TEXT DEFAULT '',
        telegram_video TEXT DEFAULT '',
        tags TEXT DEFAULT '',
        description TEXT DEFAULT '',
        status TEXT DEFAULT 'active',
        featured BOOLEAN DEFAULT FALSE,
        server TEXT DEFAULT '',
        uid TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''' if is_pg() else '''CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        game TEXT NOT NULL DEFAULT 'freefire',
        type TEXT NOT NULL DEFAULT 'id',
        title TEXT NOT NULL,
        price INTEGER DEFAULT 0,
        original_price INTEGER DEFAULT 0,
        level TEXT DEFAULT '',
        rank TEXT DEFAULT '',
        skins TEXT DEFAULT '',
        elite_pass INTEGER DEFAULT 0,
        seller TEXT DEFAULT '',
        seller_rating TEXT DEFAULT '4.5',
        views INTEGER DEFAULT 0,
        badge TEXT DEFAULT '',
        images TEXT DEFAULT '[]',
        video_url TEXT DEFAULT '',
        telegram_video TEXT DEFAULT '',
        tags TEXT DEFAULT '',
        description TEXT DEFAULT '',
        status TEXT DEFAULT 'active',
        featured INTEGER DEFAULT 0,
        server TEXT DEFAULT '',
        uid TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    cur.execute('''CREATE TABLE IF NOT EXISTS orders (
        id SERIAL PRIMARY KEY,
        order_number TEXT UNIQUE NOT NULL,
        product_id INTEGER,
        product_title TEXT,
        product_price INTEGER,
        buyer_name TEXT DEFAULT '',
        buyer_mobile TEXT DEFAULT '',
        buyer_email TEXT DEFAULT '',
        payment_method TEXT DEFAULT 'upi',
        utr_number TEXT DEFAULT '',
        payment_status TEXT DEFAULT 'pending',
        order_status TEXT DEFAULT 'pending',
        admin_note TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''' if is_pg() else '''CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_number TEXT UNIQUE NOT NULL,
        product_id INTEGER,
        product_title TEXT,
        product_price INTEGER,
        buyer_name TEXT DEFAULT '',
        buyer_mobile TEXT DEFAULT '',
        buyer_email TEXT DEFAULT '',
        payment_method TEXT DEFAULT 'upi',
        utr_number TEXT DEFAULT '',
        payment_status TEXT DEFAULT 'pending',
        order_status TEXT DEFAULT 'pending',
        admin_note TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    cur.execute('''CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT DEFAULT ''
    )''')

    # Seed settings
    defaults = {
        'site_name': 'GameVault Pro',
        'ticker': '🔥 New accounts daily · 🔒 Escrow Protected · ⚡ Fast Delivery',
        'hero_subtitle': "India's #1 marketplace for FF MAX & BGMI",
        'footer_tagline': 'Trusted by 12,000+ gamers',
        'telegram_support': '',
        'whatsapp': '',
        'upi_id': '',
        'upi_name': '',
        'usdt_wallet': '',
        'admin_password': 'admin123',
    }
    for k, v in defaults.items():
        if is_pg():
            cur.execute('INSERT INTO settings(key,value) VALUES(%s,%s) ON CONFLICT(key) DO NOTHING', (k, v))
        else:
            cur.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)', (k, v))

    # Seed products if empty
    cur.execute('SELECT COUNT(*) FROM products')
    count = cur.fetchone()[0]
    if count == 0:
        seed = [
            ('freefire','id','Elite FF MAX – Diamond Rank',1499,2200,'72','Diamond III','84',True,'xRaider99','4.8',312,'HOT','[]','','','Elite Pass,Diamond,84 Skins','Full account with 84 rare skins, Diamond III rank, 12 elite passes, and exclusive Cobra bundle.','active',True,'India','123456789'),
            ('freefire','id','Heroic FF MAX – Skyler + Chrono',2999,4500,'80','Heroic','130',True,'NeonBlazer','4.9',541,'FEATURED','[]','','','Heroic,Chrono,Skyler','Max level with Chrono & Skyler fully upgraded, 130+ skins, Heroic rank.','active',True,'India','987654321'),
            ('bgmi','id','BGMI Conqueror – M416 Glacier',3499,5000,'65','Conqueror','60',False,'ProSniperIN','4.7',290,'RARE','[]','','','Conqueror,M416 Glacier,RP','Season conqueror, M416 Glacier permanent, Kar98k Dragon, 3000+ UC spent.','active',True,'India','456789123'),
            ('bgmi','id','BGMI Ace – Dual Pan + BGS',1899,2800,'58','Ace','42',True,'ShadowGrip','4.5',178,'','[]','','','Ace,Dual Pan,BGS','Ace rank, Dual Pan permanent, BGS outfit sets, 42 gun skins.','active',False,'India',''),
            ('freefire','file','FF MAX OB47 High FPS Config',199,399,'','','',False,'ConfigKing','4.6',820,'NEW','[]','','','Config,OB47,High FPS','Latest OB47 config for 90Hz + high FPS on low-end phones.','active',False,'',''),
            ('bgmi','file','BGMI No Recoil Sensitivity Pack',149,299,'','','',False,'SenseiPro','4.4',1240,'TRENDING','[]','','','Sensitivity,No Recoil,Gyro','Best sensitivity config for zero recoil. Claw & thumbs both.','active',False,'',''),
        ]
        for s in seed:
            if is_pg():
                cur.execute('INSERT INTO products(game,type,title,price,original_price,level,rank,skins,elite_pass,seller,seller_rating,views,badge,images,video_url,telegram_video,tags,description,status,featured,server,uid) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)', s)
            else:
                cur.execute('INSERT INTO products(game,type,title,price,original_price,level,rank,skins,elite_pass,seller,seller_rating,views,badge,images,video_url,telegram_video,tags,description,status,featured,server,uid) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', s)

    conn.commit(); cur.close(); conn.close()

def row_to_product(row):
    d = dict(row)
    d['images']    = json.loads(d.get('images','[]') or '[]')
    d['elitePass'] = bool(d.pop('elite_pass', False))
    d['originalPrice'] = d.pop('original_price', 0)
    d['sellerRating']  = d.pop('seller_rating', '4.5')
    d['videoUrl']      = d.pop('video_url', '')
    d['telegramVideo'] = d.pop('telegram_video', '')
    d['featured']  = bool(d.get('featured', False))
    d['createdAt'] = d.pop('created_at', '')
    return d

def row_to_order(row):
    d = dict(row)
    d['orderNumber']   = d.pop('order_number','')
    d['productId']     = d.pop('product_id','')
    d['productTitle']  = d.pop('product_title','')
    d['productPrice']  = d.pop('product_price',0)
    d['buyerName']     = d.pop('buyer_name','')
    d['buyerMobile']   = d.pop('buyer_mobile','')
    d['buyerEmail']    = d.pop('buyer_email','')
    d['paymentMethod'] = d.pop('payment_method','upi')
    d['utrNumber']     = d.pop('utr_number','')
    d['paymentStatus'] = d.pop('payment_status','pending')
    d['orderStatus']   = d.pop('order_status','pending')
    d['adminNote']     = d.pop('admin_note','')
    d['createdAt']     = d.pop('created_at','')
    d['updatedAt']     = d.pop('updated_at','')
    return d

def get_setting(key):
    conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    cur.execute(f'SELECT value FROM settings WHERE key={ph}', (key,))
    row = cur.fetchone(); cur.close(); conn.close()
    return row[0] if row else ''

def get_all_settings():
    conn = get_db(); cur = conn.cursor()
    cur.execute('SELECT key,value FROM settings')
    rows = cur.fetchall(); cur.close(); conn.close()
    return {r[0]: r[1] for r in rows}

# ── PRODUCTS API ──────────────────────────────────────────────────────────────
@app.route('/api/products', methods=['GET'])
def get_products():
    conn = get_db(); cur = conn.cursor(cursor_factory=RealDictCursor) if is_pg() else conn.cursor()
    ph = '%s' if is_pg() else '?'
    status = request.args.get('status','active')
    game   = request.args.get('game')
    ptype  = request.args.get('type')
    q      = request.args.get('q','').lower()

    sql = 'SELECT * FROM products WHERE 1=1'
    params = []
    if status != 'all': sql += f' AND status={ph}'; params.append(status)
    if game:   sql += f' AND game={ph}';   params.append(game)
    if ptype:  sql += f' AND type={ph}';   params.append(ptype)
    if q:      sql += f' AND LOWER(title) LIKE {ph}'; params.append(f'%{q}%')
    sql += ' ORDER BY featured DESC, id DESC'
    cur.execute(sql, params)
    rows = cur.fetchall(); cur.close(); conn.close()
    if not is_pg(): rows = [dict(zip([d[0] for d in cur.description if cur.description], r)) if False else dict(r) for r in rows]
    products = [row_to_product(r) for r in rows]
    return jsonify({'success':True,'products':products,'total':len(products)})

@app.route('/api/products/<int:pid>', methods=['GET'])
def get_product(pid):
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor) if is_pg() else conn.cursor()
    ph = '%s' if is_pg() else '?'
    cur.execute(f'SELECT * FROM products WHERE id={ph}', (pid,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return jsonify({'success':False,'error':'Not found'}), 404
    # increment views
    conn2 = get_db(); cur2 = conn2.cursor()
    cur2.execute(f'UPDATE products SET views=views+1 WHERE id={ph}', (pid,))
    conn2.commit(); cur2.close(); conn2.close()
    return jsonify({'success':True,'product':row_to_product(dict(row))})

@app.route('/api/products', methods=['POST'])
def create_product():
    d = request.get_json(); conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    imgs = json.dumps(d.get('images',[]))
    cur.execute(f'''INSERT INTO products(game,type,title,price,original_price,level,rank,skins,elite_pass,seller,seller_rating,views,badge,images,video_url,telegram_video,tags,description,status,featured,server,uid)
        VALUES({ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph})''',
        (d.get('game','freefire'),d.get('type','id'),d.get('title',''),
         int(d.get('price',0)),int(d.get('originalPrice',0)),
         d.get('level',''),d.get('rank',''),d.get('skins',''),
         bool(d.get('elitePass',False)),d.get('seller',''),d.get('sellerRating','4.5'),
         int(d.get('views',0)),d.get('badge',''),imgs,
         d.get('videoUrl',''),d.get('telegramVideo',''),
         d.get('tags',''),d.get('description',''),
         d.get('status','active'),bool(d.get('featured',False)),
         d.get('server',''),d.get('uid','')))
    if is_pg():
        cur.execute('SELECT * FROM products ORDER BY id DESC LIMIT 1')
    conn.commit()
    if not is_pg():
        cur.execute('SELECT * FROM products ORDER BY id DESC LIMIT 1')
    row = cur.fetchone(); cur.close(); conn.close()
    return jsonify({'success':True,'product':row_to_product(dict(row))}), 201

@app.route('/api/products/<int:pid>', methods=['PUT'])
def update_product(pid):
    d = request.get_json(); conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    imgs = json.dumps(d.get('images',[]))
    cur.execute(f'''UPDATE products SET game={ph},type={ph},title={ph},price={ph},original_price={ph},
        level={ph},rank={ph},skins={ph},elite_pass={ph},seller={ph},seller_rating={ph},
        views={ph},badge={ph},images={ph},video_url={ph},telegram_video={ph},
        tags={ph},description={ph},status={ph},featured={ph},server={ph},uid={ph}
        WHERE id={ph}''',
        (d.get('game'),d.get('type'),d.get('title'),
         int(d.get('price',0)),int(d.get('originalPrice',0)),
         d.get('level',''),d.get('rank',''),d.get('skins',''),
         bool(d.get('elitePass',False)),d.get('seller',''),d.get('sellerRating','4.5'),
         int(d.get('views',0)),d.get('badge',''),imgs,
         d.get('videoUrl',''),d.get('telegramVideo',''),
         d.get('tags',''),d.get('description',''),
         d.get('status'),bool(d.get('featured',False)),
         d.get('server',''),d.get('uid',''),pid))
    conn.commit()
    cur.execute(f'SELECT * FROM products WHERE id={ph}', (pid,))
    row = cur.fetchone(); cur.close(); conn.close()
    return jsonify({'success':True,'product':row_to_product(dict(row))})

@app.route('/api/products/<int:pid>', methods=['DELETE'])
def delete_product(pid):
    conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    cur.execute(f'DELETE FROM products WHERE id={ph}', (pid,))
    conn.commit(); cur.close(); conn.close()
    return jsonify({'success':True})

# ── ORDERS API ────────────────────────────────────────────────────────────────
@app.route('/api/orders', methods=['POST'])
def create_order():
    d = request.get_json(); conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    order_number = 'GV' + datetime.now().strftime('%Y%m%d%H%M%S') + str(uuid.uuid4().hex[:4]).upper()
    cur.execute(f'''INSERT INTO orders(order_number,product_id,product_title,product_price,
        buyer_name,buyer_mobile,buyer_email,payment_method)
        VALUES({ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph})''',
        (order_number,d.get('productId'),d.get('productTitle'),d.get('productPrice',0),
         d.get('buyerName',''),d.get('buyerMobile',''),d.get('buyerEmail',''),
         d.get('paymentMethod','upi')))
    conn.commit()
    cur.execute(f'SELECT * FROM orders WHERE order_number={ph}', (order_number,))
    row = cur.fetchone(); cur.close(); conn.close()
    return jsonify({'success':True,'order':row_to_order(dict(row)),'orderNumber':order_number}), 201

@app.route('/api/orders/<order_number>/utr', methods=['PUT'])
def submit_utr(order_number):
    d = request.get_json(); conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    cur.execute(f'''UPDATE orders SET utr_number={ph},payment_status='submitted',
        order_status='payment_received',updated_at={ph} WHERE order_number={ph}''',
        (d.get('utrNumber',''), datetime.now().isoformat(), order_number))
    conn.commit()
    cur.execute(f'SELECT * FROM orders WHERE order_number={ph}', (order_number,))
    row = cur.fetchone(); cur.close(); conn.close()
    return jsonify({'success':True,'order':row_to_order(dict(row))})

@app.route('/api/orders/<order_number>', methods=['GET'])
def get_order(order_number):
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor) if is_pg() else conn.cursor()
    ph = '%s' if is_pg() else '?'
    cur.execute(f'SELECT * FROM orders WHERE order_number={ph}', (order_number,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return jsonify({'success':False,'error':'Order not found'}), 404
    return jsonify({'success':True,'order':row_to_order(dict(row))})

@app.route('/api/orders/mobile/<mobile>', methods=['GET'])
def get_orders_by_mobile(mobile):
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor) if is_pg() else conn.cursor()
    ph = '%s' if is_pg() else '?'
    cur.execute(f'SELECT * FROM orders WHERE buyer_mobile={ph} ORDER BY id DESC', (mobile,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return jsonify({'success':True,'orders':[row_to_order(dict(r)) for r in rows]})

# Admin orders
@app.route('/api/admin/orders', methods=['GET'])
def admin_orders():
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor) if is_pg() else conn.cursor()
    status = request.args.get('status','all')
    sql = 'SELECT * FROM orders'
    params = []
    ph = '%s' if is_pg() else '?'
    if status != 'all':
        sql += f' WHERE order_status={ph}'; params.append(status)
    sql += ' ORDER BY id DESC'
    cur.execute(sql, params)
    rows = cur.fetchall(); cur.close(); conn.close()
    return jsonify({'success':True,'orders':[row_to_order(dict(r)) for r in rows]})

@app.route('/api/admin/orders/<int:oid>', methods=['PUT'])
def update_order(oid):
    d = request.get_json(); conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    cur.execute(f'''UPDATE orders SET order_status={ph},payment_status={ph},
        admin_note={ph},updated_at={ph} WHERE id={ph}''',
        (d.get('orderStatus'),d.get('paymentStatus'),
         d.get('adminNote',''), datetime.now().isoformat(), oid))
    conn.commit(); cur.close(); conn.close()
    return jsonify({'success':True})

# ── UPLOADS ───────────────────────────────────────────────────────────────────
@app.route('/api/upload/image', methods=['POST'])
def upload_image():
    if 'file' not in request.files: return jsonify({'success':False,'error':'No file'}), 400
    f = request.files['file']
    if not ('.' in f.filename and f.filename.rsplit('.',1)[1].lower() in {'png','jpg','jpeg','gif','webp'}):
        return jsonify({'success':False,'error':'Invalid type'}), 400
    ext = f.filename.rsplit('.',1)[1].lower()
    fn  = f'{uuid.uuid4().hex}.{ext}'
    f.save(os.path.join(UPLOAD_DIR,'images',fn))
    return jsonify({'success':True,'url':f'{request.host_url.rstrip("/")}/uploads/images/{fn}','filename':fn})

@app.route('/api/upload/video', methods=['POST'])
def upload_video():
    if 'file' not in request.files: return jsonify({'success':False,'error':'No file'}), 400
    f = request.files['file']
    if not ('.' in f.filename and f.filename.rsplit('.',1)[1].lower() in {'mp4','mov','avi','mkv','webm'}):
        return jsonify({'success':False,'error':'Invalid type'}), 400
    ext = f.filename.rsplit('.',1)[1].lower()
    fn  = f'{uuid.uuid4().hex}.{ext}'
    f.save(os.path.join(UPLOAD_DIR,'videos',fn))
    return jsonify({'success':True,'url':f'{request.host_url.rstrip("/")}/uploads/videos/{fn}','filename':fn})

@app.route('/api/upload/delete', methods=['POST'])
def delete_upload():
    d  = request.get_json(); fn = secure_filename(d.get('filename',''))
    folder = d.get('folder','images')
    if fn:
        fp = os.path.join(UPLOAD_DIR, folder, fn)
        if os.path.exists(fp): os.remove(fp)
    return jsonify({'success':True})

@app.route('/uploads/<path:filename>')
def serve_upload(filename):
    return send_from_directory(UPLOAD_DIR, filename)

# ── SETTINGS API ──────────────────────────────────────────────────────────────
@app.route('/api/settings', methods=['GET'])
def api_get_settings():
    s = get_all_settings()
    s.pop('admin_password', None)
    return jsonify({'success':True,'settings':s})

@app.route('/api/settings', methods=['PUT'])
def api_update_settings():
    d = request.get_json(); conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    for k, v in d.items():
        if is_pg():
            cur.execute('INSERT INTO settings(key,value) VALUES(%s,%s) ON CONFLICT(key) DO UPDATE SET value=%s', (k,v,v))
        else:
            cur.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)', (k,v))
    conn.commit(); cur.close(); conn.close()
    return jsonify({'success':True})

# ── STATS API ─────────────────────────────────────────────────────────────────
@app.route('/api/stats')
def get_stats():
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor) if is_pg() else conn.cursor()
    cur.execute('SELECT COUNT(*) as c FROM products'); t = cur.fetchone()
    cur.execute("SELECT COUNT(*) as c FROM products WHERE status='active'"); a = cur.fetchone()
    cur.execute("SELECT COUNT(*) as c FROM products WHERE featured=TRUE" if is_pg() else "SELECT COUNT(*) as c FROM products WHERE featured=1"); ft = cur.fetchone()
    cur.execute("SELECT COUNT(*) as c FROM products WHERE game='freefire'"); ff = cur.fetchone()
    cur.execute("SELECT COUNT(*) as c FROM products WHERE game='bgmi'"); bg = cur.fetchone()
    cur.execute('SELECT COUNT(*) as c FROM orders'); ot = cur.fetchone()
    cur.execute("SELECT COUNT(*) as c FROM orders WHERE order_status='delivered'"); od = cur.fetchone()
    cur.execute("SELECT COUNT(*) as c FROM orders WHERE order_status='payment_received'"); op = cur.fetchone()
    cur.close(); conn.close()
    return jsonify({'success':True,'stats':{
        'total':t['c'],'active':a['c'],'featured':ft['c'],
        'freefire':ff['c'],'bgmi':bg['c'],
        'totalOrders':ot['c'],'delivered':od['c'],'pendingPayment':op['c']
    }})

# ── ADMIN AUTH ────────────────────────────────────────────────────────────────
@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    d = request.get_json()
    pw = get_setting('admin_password') or 'admin123'
    if d.get('password') == pw:
        return jsonify({'success':True,'token':'gv_admin_ok'})
    return jsonify({'success':False,'error':'Wrong password'}), 401

# ── SERVE ADMIN PAGE ──────────────────────────────────────────────────────────
@app.route('/admin')
@app.route('/admin/')
def serve_admin():
    return send_from_directory(STATIC_DIR, 'admin.html')

# ── SERVE CLIENT ──────────────────────────────────────────────────────────────
@app.route('/', defaults={'path':''})
@app.route('/<path:path>')
def serve_client(path):
    if path.startswith('api/') or path.startswith('uploads/') or path == 'health':
        return jsonify({'error':'not found'}), 404
    if path and os.path.exists(os.path.join(STATIC_DIR, path)):
        return send_from_directory(STATIC_DIR, path)
    return send_from_directory(STATIC_DIR, 'index.html')

@app.route('/health')
def health():
    return jsonify({'status':'ok'})

# ── INIT ──────────────────────────────────────────────────────────────────────
try:
    init_db()
    print('✅ Database initialized')
except Exception as e:
    print(f'⚠️ DB init error: {e}')

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
