import sys, os, sqlite3, shutil, csv
from pathlib import Path
from datetime import date, datetime
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import *
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
DATA_DIR = APP_DIR / 'MyFinance_Data'; DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / 'my_finance.db'
LEGACY = Path(os.getenv('APPDATA', str(Path.home()))) / 'MyFinance' / 'my_finance.db'
if not DB_PATH.exists() and LEGACY.exists(): shutil.copy2(LEGACY, DB_PATH)

PALETTES = {
 'Светлая · зелёная': ('#f3f6f3','#ffffff','#202923','#27845b','#dceee4','#dfe7e0'),
 'Светлая · синяя': ('#f2f5fa','#ffffff','#202936','#3478c8','#e0ebfa','#dfe6ef'),
 'Светлая · графит': ('#f2f2f4','#ffffff','#242428','#555b66','#e6e7ea','#e1e1e5'),
 'Тёмная · зелёная': ('#171c19','#222923','#edf3ee','#55b987','#294b39','#354139'),
 'Тёмная · синяя': ('#171c25','#222b38','#edf2fa','#70a9ef','#2b405b','#384557'),
 'Тёмная · графит': ('#19191c','#252529','#f0f0f2','#b3b7c1','#3a3b42','#3b3b42')}

def fmt(v): return f'{float(v or 0):,.2f}'.replace(',', ' ').replace('.', ',')
def num(s): return float(str(s).replace(' ', '').replace('\u00a0','').replace(',', '.'))
def ask_num(parent, title, label):
    s, ok = QInputDialog.getText(parent,title,label)
    if not ok: return None
    try: return num(s)
    except: QMessageBox.warning(parent,'Ошибка','Введи корректное число.'); return None

class Chart(FigureCanvasQTAgg):
    def __init__(self):
        self.fig=Figure(figsize=(7,2.4), tight_layout=True); self.ax=self.fig.add_subplot(111)
        super().__init__(self.fig); self.setMinimumHeight(230)

class App(QMainWindow):
 def __init__(self):
    super().__init__(); self.setWindowTitle('My Finance'); self.resize(1240,800); self.setMinimumSize(980,650)
    self.db=sqlite3.connect(DB_PATH); self.db.row_factory=sqlite3.Row
    self.db.executescript('''CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY,date TEXT NOT NULL,kind TEXT NOT NULL,category TEXT NOT NULL,amount REAL NOT NULL,note TEXT);
    CREATE TABLE IF NOT EXISTS goals(id INTEGER PRIMARY KEY,title TEXT,target REAL,saved REAL);
    CREATE TABLE IF NOT EXISTS investments(id INTEGER PRIMARY KEY,title TEXT,amount REAL,note TEXT);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE IF NOT EXISTS bonds(id INTEGER PRIMARY KEY,name TEXT NOT NULL,quantity INTEGER NOT NULL,price REAL NOT NULL,nominal REAL NOT NULL,rate REAL NOT NULL,coupon REAL NOT NULL,frequency INTEGER NOT NULL,maturity TEXT NOT NULL);'''); self.db.commit()
    row=self.db.execute("SELECT value FROM settings WHERE key='theme'").fetchone(); self.theme=row[0] if row and row[0] in PALETTES else 'Светлая · зелёная'
    self.build(); self.apply_theme(); self.show_page('Операции')
 def build(self):
    root=QWidget(); self.setCentralWidget(root); layout=QHBoxLayout(root); layout.setContentsMargins(0,0,0,0); layout.setSpacing(0)
    self.side=QFrame(); self.side.setFixedWidth(205); sl=QVBoxLayout(self.side); sl.setContentsMargins(15,22,15,15)
    brand=QLabel('◆  MY FINANCE'); brand.setFont(QFont('Segoe UI',16,QFont.Bold)); sl.addWidget(brand); sl.addWidget(QLabel('ЛИЧНЫЙ ФИНАНСОВЫЙ УЧЁТ'))
    self.nav={}
    for name in ['Операции','Аналитика','Накопления','Облигации','Настройки']:
      b=QPushButton(name); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(lambda checked=False,n=name:self.show_page(n)); sl.addWidget(b); self.nav[name]=b
    sl.addStretch(); self.side_summary=QLabel(); sl.addWidget(self.side_summary); layout.addWidget(self.side)
    self.body=QWidget(); self.body_layout=QVBoxLayout(self.body); self.body_layout.setContentsMargins(25,22,25,20); layout.addWidget(self.body,1)
 def apply_theme(self):
    bg,panel,fg,accent,soft,line=PALETTES[self.theme]
    self.setStyleSheet(f'''QMainWindow,QWidget{{background:{bg};color:{fg};font-family:'Segoe UI';font-size:10pt}} QFrame#panel,QGroupBox{{background:{panel};border:1px solid {line};border-radius:9px}} QPushButton{{background:{soft};border:0;border-radius:6px;padding:8px 12px}} QPushButton:hover{{border:1px solid {accent}}} QPushButton#primary{{background:{accent};color:white;font-weight:600}} QLineEdit,QComboBox,QDateEdit,QSpinBox,QDoubleSpinBox{{background:{panel};border:1px solid {line};border-radius:5px;padding:7px;min-height:20px}} QTableWidget{{background:{panel};alternate-background-color:{bg};gridline-color:{line};border:1px solid {line};selection-background-color:{soft}}} QHeaderView::section{{background:{soft};padding:8px;border:0;font-weight:600}}''')
    for n,b in self.nav.items(): b.setStyleSheet(f'background:{soft if n==getattr(self,"page","") else panel};text-align:left;padding:11px;color:{accent if n==getattr(self,"page","") else fg};font-weight:600')
 def clear(self):
    while self.body_layout.count():
      item=self.body_layout.takeAt(0); w=item.widget()
      if w: w.deleteLater()
 def heading(self,title,sub=''):
    h=QLabel(title); h.setFont(QFont('Segoe UI',22,QFont.Bold)); self.body_layout.addWidget(h)
    if sub: s=QLabel(sub); s.setStyleSheet('color:#87918a'); self.body_layout.addWidget(s)
 def panel(self):
    w=QFrame(); w.setObjectName('panel'); return w
 def button(self,text,fn,primary=False):
    b=QPushButton(text); b.clicked.connect(fn)
    if primary: b.setObjectName('primary')
    return b
 def show_page(self,name):
    self.page=name; self.clear(); self.apply_theme()
    for n,b in self.nav.items(): b.setStyleSheet(f'text-align:left;padding:11px;background:{PALETTES[self.theme][4] if n==name else PALETTES[self.theme][1]};color:{PALETTES[self.theme][3] if n==name else PALETTES[self.theme][2]};font-weight:600')
    {'Операции':self.transactions,'Аналитика':self.analytics,'Накопления':self.goals,'Облигации':self.bonds,'Настройки':self.settings}[name]()
    self.update_summary()
 def update_summary(self):
    r=dict(self.db.execute('SELECT kind,SUM(amount) FROM transactions GROUP BY kind').fetchall()); inc=r.get('Доход',0) or 0; exp=r.get('Расход',0) or 0
    self.side_summary.setText(f'ДОХОДЫ   {fmt(inc)} ₽\nРАСХОДЫ  {fmt(exp)} ₽\n\nДанные хранятся локально')
 def table(self,headers,rows):
    t=QTableWidget(len(rows),len(headers)); t.setHorizontalHeaderLabels(headers); t.setAlternatingRowColors(True); t.setEditTriggers(QAbstractItemView.NoEditTriggers); t.setSelectionBehavior(QAbstractItemView.SelectRows); t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    for i,row in enumerate(rows):
      for j,val in enumerate(row): t.setItem(i,j,QTableWidgetItem(str(val if val is not None else '')))
    return t
 def transactions(self):
    self.heading('Операции','Добавляй и редактируй доходы и расходы. Все записи сохраняются локально.')
    form=self.panel(); fl=QFormLayout(form); self.tx_date=QDateEdit(); self.tx_date.setCalendarPopup(True); self.tx_date.setDate(date.today()); self.tx_kind=QComboBox(); self.tx_kind.addItems(['Доход','Расход']); self.tx_cat=QLineEdit(); self.tx_cat.setPlaceholderText('Например, Продукты'); self.tx_amount=QLineEdit(); self.tx_amount.setPlaceholderText('0,00'); self.tx_note=QLineEdit(); self.tx_note.setPlaceholderText('Комментарий')
    row=QHBoxLayout();
    for label,w in [('Дата',self.tx_date),('Тип',self.tx_kind),('Категория',self.tx_cat),('Сумма, ₽',self.tx_amount),('Комментарий',self.tx_note)]: row.addWidget(w,1)
    fl.addRow(row); actions=QHBoxLayout(); actions.addWidget(self.button('＋ Добавить',self.add_tx,True)); actions.addWidget(self.button('Сохранить изменения',self.edit_tx)); actions.addWidget(self.button('Удалить',self.delete_tx)); actions.addStretch(); fl.addRow(actions); self.body_layout.addWidget(form)
    bar=QHBoxLayout(); self.tx_filter=QComboBox(); self.tx_filter.addItems(['Все','Доход','Расход']); self.tx_filter.currentIndexChanged.connect(self.refresh_tx); bar.addWidget(QLabel('Фильтр:')); bar.addWidget(self.tx_filter); bar.addStretch(); self.body_layout.addLayout(bar)
    self.tx_table=QTableWidget(); self.tx_table.setColumnCount(6); self.tx_table.setHorizontalHeaderLabels(['ID','Дата','Тип','Категория','Сумма, ₽','Комментарий']); self.tx_table.setColumnHidden(0,True); self.tx_table.setSelectionBehavior(QAbstractItemView.SelectRows); self.tx_table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.tx_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); self.tx_table.itemSelectionChanged.connect(self.pick_tx); self.body_layout.addWidget(self.tx_table,1); self.refresh_tx()
 def refresh_tx(self):
    if not hasattr(self,'tx_table'): return
    kind=self.tx_filter.currentText(); q='SELECT * FROM transactions'; args=[]
    if kind!='Все': q+=' WHERE kind=?'; args=[kind]
    q+=' ORDER BY date DESC,id DESC'; rows=self.db.execute(q,args).fetchall(); self.tx_table.setRowCount(len(rows))
    for i,r in enumerate(rows):
      vals=[r['id'],r['date'],r['kind'],r['category'],fmt(r['amount']),r['note'] or '']
      for j,v in enumerate(vals): self.tx_table.setItem(i,j,QTableWidgetItem(str(v)))
 def pick_tx(self):
    i=self.tx_table.currentRow()
    if i<0:return
    self.selected_id=int(self.tx_table.item(i,0).text()); r=self.db.execute('SELECT * FROM transactions WHERE id=?',(self.selected_id,)).fetchone(); self.tx_date.setDate(datetime.strptime(r['date'],'%Y-%m-%d').date()); self.tx_kind.setCurrentText(r['kind']); self.tx_cat.setText(r['category']); self.tx_amount.setText(str(r['amount'])); self.tx_note.setText(r['note'] or '')
 def add_tx(self):
    try:
      d=self.tx_date.date().toString('yyyy-MM-dd'); kind=self.tx_kind.currentText(); cat=self.tx_cat.text().strip(); a=num(self.tx_amount.text());
      if not cat or a<=0: raise ValueError()
    except: QMessageBox.warning(self,'Проверь данные','Укажи категорию и сумму больше нуля.'); return
    self.db.execute('INSERT INTO transactions(date,kind,category,amount,note) VALUES(?,?,?,?,?)',(d,kind,cat,a,self.tx_note.text().strip())); self.db.commit(); self.tx_cat.clear(); self.tx_amount.clear(); self.tx_note.clear(); self.refresh_tx(); self.update_summary()
 def edit_tx(self):
    if not hasattr(self,'selected_id'): QMessageBox.information(self,'Выбор','Выбери запись в таблице.'); return
    try:
      a=num(self.tx_amount.text()); cat=self.tx_cat.text().strip();
      if a<=0 or not cat: raise ValueError()
      self.db.execute('UPDATE transactions SET date=?,kind=?,category=?,amount=?,note=? WHERE id=?',(self.tx_date.date().toString('yyyy-MM-dd'),self.tx_kind.currentText(),cat,a,self.tx_note.text().strip(),self.selected_id)); self.db.commit(); self.refresh_tx(); self.update_summary()
    except: QMessageBox.warning(self,'Ошибка','Проверь сумму и категорию.')
 def delete_tx(self):
    if not hasattr(self,'selected_id'): return
    if QMessageBox.question(self,'Удалить','Удалить выбранную операцию?')==QMessageBox.Yes:
      self.db.execute('DELETE FROM transactions WHERE id=?',(self.selected_id,)); self.db.commit(); del self.selected_id; self.refresh_tx(); self.update_summary()
 def analytics(self):
    self.heading('Аналитика','Сводка, динамика по месяцам и расходы по категориям.')
    filt=QHBoxLayout(); self.a_from=QDateEdit(); self.a_from.setCalendarPopup(True); self.a_from.setDate(date(date.today().year,1,1)); self.a_to=QDateEdit(); self.a_to.setCalendarPopup(True); self.a_to.setDate(date.today()); self.a_cat=QComboBox(); self.a_cat.addItem('Все категории'); self.a_cat.addItems([r[0] for r in self.db.execute('SELECT DISTINCT category FROM transactions ORDER BY category')]); self.a_cat.setEditable(True); b=self.button('Применить',self.refresh_analytics,True)
    for w in [QLabel('С'),self.a_from,QLabel('По'),self.a_to,QLabel('Категория'),self.a_cat,b]: filt.addWidget(w)
    self.body_layout.addLayout(filt); self.metrics=QHBoxLayout(); self.body_layout.addLayout(self.metrics); self.chart=Chart(); self.body_layout.addWidget(self.chart,1); self.refresh_analytics()
 def refresh_analytics(self):
    if not hasattr(self,'chart'):return
    start=self.a_from.date().toString('yyyy-MM-dd'); end=self.a_to.date().toString('yyyy-MM-dd'); cat=self.a_cat.currentText()
    q='SELECT kind,SUM(amount) FROM transactions WHERE date BETWEEN ? AND ?'; args=[start,end]
    if cat!='Все категории': q+=' AND category=?'; args.append(cat)
    q+=' GROUP BY kind'; sums=dict(self.db.execute(q,args).fetchall()); inc=sums.get('Доход') or 0; exp=sums.get('Расход') or 0
    while self.metrics.count(): self.metrics.takeAt(0).widget().deleteLater()
    for title,val in [('Доходы',inc),('Расходы',exp),('Баланс',inc-exp)]:
      box=self.panel(); lay=QVBoxLayout(box); lab=QLabel(title); val_lab=QLabel(fmt(val)+' ₽'); val_lab.setFont(QFont('Segoe UI',16,QFont.Bold)); lay.addWidget(lab); lay.addWidget(val_lab); self.metrics.addWidget(box)
    months=[]; incomes=[]; expenses=[]
    for m in range(1,13):
      key=f'{date.today().year}-{m:02d}'; r=self.db.execute("SELECT kind,SUM(amount) FROM transactions WHERE substr(date,1,7)=?"+(" AND category=?" if cat!='Все категории' else '')+' GROUP BY kind', (key,cat) if cat!='Все категории' else (key,)).fetchall(); d=dict(r); months.append(key[5:]); incomes.append(d.get('Доход') or 0); expenses.append(d.get('Расход') or 0)
    self.chart.ax.clear(); x=list(range(12)); self.chart.ax.bar([i-.18 for i in x],incomes,width=.36,label='Доходы'); self.chart.ax.bar([i+.18 for i in x],expenses,width=.36,label='Расходы'); self.chart.ax.set_xticks(x,months); self.chart.ax.legend(frameon=False); self.chart.ax.grid(axis='y',alpha=.2); self.chart.draw()
 def goals(self):
    self.heading('Накопления','Цели и прогресс накоплений.')
    f=self.panel(); l=QHBoxLayout(f); self.goal_name=QLineEdit(); self.goal_name.setPlaceholderText('Название цели'); self.goal_target=QLineEdit(); self.goal_target.setPlaceholderText('Целевая сумма'); self.goal_saved=QLineEdit(); self.goal_saved.setPlaceholderText('Уже накоплено'); l.addWidget(self.goal_name); l.addWidget(self.goal_target); l.addWidget(self.goal_saved); l.addWidget(self.button('Добавить цель',self.add_goal,True)); self.body_layout.addWidget(f)
    self.goal_list=QVBoxLayout(); self.body_layout.addLayout(self.goal_list); self.refresh_goals(); self.body_layout.addStretch()
 def refresh_goals(self):
    while self.goal_list.count(): self.goal_list.takeAt(0).widget().deleteLater()
    for r in self.db.execute('SELECT * FROM goals ORDER BY id DESC'):
      box=self.panel(); l=QVBoxLayout(box); l.addWidget(QLabel(f"{r['title']}  ·  {fmt(r['saved'])} / {fmt(r['target'])} ₽")); p=QProgressBar(); p.setValue(min(100,int(r['saved']/r['target']*100)) if r['target'] else 0); l.addWidget(p); row=QHBoxLayout(); row.addWidget(self.button('Пополнить',lambda _,gid=r['id']:self.topup(gid))); row.addWidget(self.button('Удалить',lambda _,gid=r['id']:self.remove_goal(gid))); row.addStretch(); l.addLayout(row); self.goal_list.addWidget(box)
 def add_goal(self):
    try:
      title=self.goal_name.text().strip(); target=num(self.goal_target.text()); saved=num(self.goal_saved.text() or '0');
      if not title or target<=0 or saved<0: raise ValueError()
      self.db.execute('INSERT INTO goals(title,target,saved) VALUES(?,?,?)',(title,target,saved)); self.db.commit(); self.goal_name.clear(); self.goal_target.clear(); self.goal_saved.clear(); self.refresh_goals()
    except: QMessageBox.warning(self,'Ошибка','Проверь название и суммы.')
 def topup(self,gid):
    a=ask_num(self,'Пополнить','Сумма пополнения, ₽')
    if a and a>0:self.db.execute('UPDATE goals SET saved=saved+? WHERE id=?',(a,gid)); self.db.commit(); self.refresh_goals()
 def remove_goal(self,gid):
    if QMessageBox.question(self,'Удалить','Удалить цель?')==QMessageBox.Yes:self.db.execute('DELETE FROM goals WHERE id=?',(gid,)); self.db.commit(); self.refresh_goals()
 def bonds(self):
    self.heading('Инвестиции · облигации','Добавляй покупки и параметры выпуска — расчёт купонов выполняется автоматически.')
    f=self.panel(); form=QFormLayout(f); self.b_name=QLineEdit(); self.b_name.setPlaceholderText('Например, ОФЗ 262xx'); self.b_qty=QSpinBox(); self.b_qty.setRange(1,10000000); self.b_price=QDoubleSpinBox(); self.b_price.setRange(.01,10000000); self.b_price.setValue(1000); self.b_nom=QDoubleSpinBox(); self.b_nom.setRange(.01,10000000); self.b_nom.setValue(1000); self.b_rate=QDoubleSpinBox(); self.b_rate.setRange(0,100); self.b_rate.setDecimals(3); self.b_rate.setSuffix(' % годовых'); self.b_coupon=QDoubleSpinBox(); self.b_coupon.setRange(0,1000000); self.b_coupon.setSuffix(' ₽ / облигацию'); self.b_freq=QComboBox(); self.b_freq.addItems(['1','2','4','12']); self.b_mat=QDateEdit(); self.b_mat.setCalendarPopup(True); self.b_mat.setDate(date(date.today().year+3, date.today().month, min(date.today().day,28)))
    form.addRow('Название выпуска',self.b_name); row=QHBoxLayout(); row.addWidget(QLabel('Количество')); row.addWidget(self.b_qty); row.addWidget(QLabel('Цена покупки, ₽')); row.addWidget(self.b_price); row.addWidget(QLabel('Номинал, ₽')); row.addWidget(self.b_nom); form.addRow(row); row2=QHBoxLayout(); row2.addWidget(QLabel('Ставка')); row2.addWidget(self.b_rate); row2.addWidget(QLabel('Купон (если задан суммой)')); row2.addWidget(self.b_coupon); row2.addWidget(QLabel('Выплат в год')); row2.addWidget(self.b_freq); form.addRow(row2); form.addRow('Погашение',self.b_mat); form.addRow(self.button('＋ Добавить облигации',self.add_bond,True)); self.body_layout.addWidget(f)
    self.b_table=QTableWidget(); self.b_table.setColumnCount(8); self.b_table.setHorizontalHeaderLabels(['Выпуск','Кол-во','Вложено, ₽','Купон / шт.','Купонов в год','Доход / год, ₽','Погашение','']); self.b_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); self.b_table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.body_layout.addWidget(self.b_table,1); self.refresh_bonds()
 def add_bond(self):
    name=self.b_name.text().strip()
    if not name: QMessageBox.warning(self,'Ошибка','Укажи название облигации.'); return
    qty=self.b_qty.value(); price=self.b_price.value(); nominal=self.b_nom.value(); freq=int(self.b_freq.currentText()); rate=self.b_rate.value(); coupon=self.b_coupon.value(); mat=self.b_mat.date().toString('yyyy-MM-dd')
    self.db.execute('INSERT INTO bonds(name,quantity,price,nominal,rate,coupon,frequency,maturity) VALUES(?,?,?,?,?,?,?,?)',(name,qty,price,nominal,rate,coupon,freq,mat)); self.db.commit(); self.b_name.clear(); self.refresh_bonds()
 def refresh_bonds(self):
    if not hasattr(self,'b_table'):return
    rows=self.db.execute('SELECT * FROM bonds ORDER BY id DESC').fetchall(); self.b_table.setRowCount(len(rows)); total=0
    for i,r in enumerate(rows):
      cp=r['coupon'] if r['coupon']>0 else r['nominal']*r['rate']/100/r['frequency']; annual=cp*r['frequency']*r['quantity']; total+=annual; vals=[r['name'],r['quantity'],fmt(r['price']*r['quantity']),fmt(cp),r['frequency'],fmt(annual),r['maturity'],'Удалить']
      for j,v in enumerate(vals): self.b_table.setItem(i,j,QTableWidgetItem(str(v)))
      self.b_table.item(i,7).setData(Qt.UserRole,r['id'])
    self.b_table.cellClicked.connect(self.bond_click); self.bond_total.setText(f'Ожидаемый купонный доход в год: {fmt(total)} ₽') if hasattr(self,'bond_total') else None
    if not hasattr(self,'bond_total'): self.bond_total=QLabel(f'Ожидаемый купонный доход в год: {fmt(total)} ₽'); self.body_layout.insertWidget(2,self.bond_total)
    else:self.bond_total.setText(f'Ожидаемый купонный доход в год: {fmt(total)} ₽')
 def bond_click(self,row,col):
    if col==7:
      item=self.b_table.item(row,7); gid=item.data(Qt.UserRole)
      if QMessageBox.question(self,'Удалить','Удалить эту облигацию из списка?')==QMessageBox.Yes:self.db.execute('DELETE FROM bonds WHERE id=?',(gid,)); self.db.commit(); self.refresh_bonds()
 def settings(self):
    self.heading('Настройки','Темы, резервная копия и перенос данных между компьютерами.')
    box=self.panel(); l=QVBoxLayout(box); l.addWidget(QLabel('Цветовая тема')); self.theme_combo=QComboBox(); self.theme_combo.addItems(PALETTES); self.theme_combo.setCurrentText(self.theme); l.addWidget(self.theme_combo); l.addWidget(self.button('Применить тему',self.set_theme,True)); l.addWidget(QLabel(f'База данных: {DB_PATH}')); row=QHBoxLayout(); row.addWidget(self.button('Создать резервную копию',self.backup)); row.addWidget(self.button('Экспорт операций CSV',self.export_csv)); row.addStretch(); l.addLayout(row); l.addWidget(QLabel('Для переноса скопируй MyFinance.exe вместе с папкой MyFinance_Data. При обновлении заменяй только EXE.')); self.body_layout.addWidget(box); self.body_layout.addStretch()
 def set_theme(self):
    self.theme=self.theme_combo.currentText(); self.db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('theme',?)",(self.theme,)); self.db.commit(); self.apply_theme(); self.show_page('Настройки')
 def backup(self):
    path,_=QFileDialog.getSaveFileName(self,'Сохранить резервную копию','my_finance_backup.db','SQLite (*.db)')
    if path:self.db.commit(); shutil.copy2(DB_PATH,path); QMessageBox.information(self,'Готово','Резервная копия сохранена.')
 def export_csv(self):
    path,_=QFileDialog.getSaveFileName(self,'Экспорт операций','my_finance_operations.csv','CSV (*.csv)')
    if path:
      with open(path,'w',newline='',encoding='utf-8-sig') as f:
       w=csv.writer(f,delimiter=';'); w.writerow(['Дата','Тип','Категория','Сумма','Комментарий']); w.writerows(self.db.execute('SELECT date,kind,category,amount,note FROM transactions ORDER BY date,id'))
      QMessageBox.information(self,'Готово','Операции экспортированы.')
 def closeEvent(self,event): self.db.commit(); self.db.close(); event.accept()

if __name__=='__main__':
 app=QApplication(sys.argv); app.setFont(QFont('Segoe UI',10)); w=App(); w.show(); sys.exit(app.exec())
