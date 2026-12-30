import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import sqlite3, csv, shutil, os, sys
from pathlib import Path
from datetime import date, datetime, timedelta
from collections import defaultdict

APP_NAME = "My Finance"
# The database is kept separately from the EXE. Replacing the EXE during an update
# will not overwrite the user's transactions.
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "MyFinance_Data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "my_finance.db"
# One-time migration from the earlier build, which stored its database in
# %APPDATA%\\MyFinance. The old file is copied, never moved or deleted.
LEGACY_BASE = Path(os.getenv("APPDATA", str(Path.home()))) / "MyFinance"
LEGACY_DB = LEGACY_BASE / "my_finance.db"
if not DB_PATH.exists() and LEGACY_DB.exists():
    shutil.copy2(LEGACY_DB, DB_PATH)

THEMES = {
    "Светлая · зелёная": {"bg":"#f5f7f5","panel":"#ffffff","panel2":"#edf2ee","text":"#202923","muted":"#758078","accent":"#27845b","accent2":"#dceee4","red":"#d65b55","line":"#e1e8e2"},
    "Светлая · синяя": {"bg":"#f4f7fb","panel":"#ffffff","panel2":"#eaf0f8","text":"#202936","muted":"#748195","accent":"#3478c8","accent2":"#e0ebfa","red":"#d65b55","line":"#dfe6ef"},
    "Светлая · графит": {"bg":"#f4f4f5","panel":"#ffffff","panel2":"#ededf0","text":"#242428","muted":"#77777f","accent":"#555b66","accent2":"#e6e7ea","red":"#d65b55","line":"#e3e3e6"},
    "Тёмная · зелёная": {"bg":"#171c19","panel":"#202823","panel2":"#2a342d","text":"#edf3ee","muted":"#9aa79d","accent":"#55b987","accent2":"#294b39","red":"#f07870","line":"#354139"},
    "Тёмная · синяя": {"bg":"#171c25","panel":"#222b38","panel2":"#2c3949","text":"#edf2fa","muted":"#9aa9bd","accent":"#70a9ef","accent2":"#2b405b","red":"#f07870","line":"#384557"},
    "Тёмная · графит": {"bg":"#19191c","panel":"#252529","panel2":"#303035","text":"#f0f0f2","muted":"#a1a1a8","accent":"#b3b7c1","accent2":"#3a3b42","red":"#f07870","line":"#3b3b42"},
}

def money(value):
    return f"{float(value or 0):,.2f}".replace(",", " ").replace(".", ",")

def parse_money(value):
    return float(value.strip().replace(" ", "").replace("\u00a0", "").replace(",", "."))

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1240x800")
        self.minsize(980, 650)
        self.db = sqlite3.connect(DB_PATH)
        self.db.execute("""CREATE TABLE IF NOT EXISTS transactions(
            id INTEGER PRIMARY KEY, date TEXT NOT NULL, kind TEXT NOT NULL,
            category TEXT NOT NULL, amount REAL NOT NULL, note TEXT)""")
        self.db.execute("CREATE TABLE IF NOT EXISTS goals(id INTEGER PRIMARY KEY, title TEXT, target REAL, saved REAL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS investments(id INTEGER PRIMARY KEY, title TEXT, amount REAL, note TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
        self.db.commit()
        self.theme_name = self.setting("theme", "Светлая · зелёная")
        if self.theme_name not in THEMES: self.theme_name = "Светлая · зелёная"
        self.colors = THEMES[self.theme_name]
        self.selected_tx_id = None
        self.configure(bg=self.colors["bg"])
        self.style()
        self.build_shell()
        self.show_page("Операции")
        self.protocol("WM_DELETE_WINDOW", self.close)

    def setting(self, key, default):
        try:
            row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return row[0] if row else default
        except sqlite3.OperationalError:
            return default

    def save_setting(self, key, value):
        self.db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
        self.db.commit()

    def style(self):
        c=self.colors; s=ttk.Style(self); s.theme_use("clam")
        s.configure("Treeview", background=c["panel"], foreground=c["text"], fieldbackground=c["panel"],
                    rowheight=31, borderwidth=0, font=("Segoe UI", 9))
        s.configure("Treeview.Heading", background=c["panel2"], foreground=c["accent"],
                    relief="flat", font=("Segoe UI", 9, "bold"))
        s.map("Treeview", background=[("selected",c["accent2"])], foreground=[("selected",c["text"])])
        s.configure("TCombobox", fieldbackground=c["panel2"], background=c["panel2"], foreground=c["text"], arrowcolor=c["accent"])
        s.configure("Vertical.TScrollbar", background=c["panel2"], troughcolor=c["bg"], arrowcolor=c["muted"])

    def build_shell(self):
        c=self.colors
        self.sidebar=tk.Frame(self,bg=c["panel"],width=215); self.sidebar.pack(side="left",fill="y"); self.sidebar.pack_propagate(False)
        tk.Label(self.sidebar,text="◆  MY FINANCE",bg=c["panel"],fg=c["accent"],font=("Segoe UI",16,"bold")).pack(anchor="w",padx=19,pady=(26,3))
        tk.Label(self.sidebar,text="ЛИЧНЫЙ ФИНАНСОВЫЙ УЧЁТ",bg=c["panel"],fg=c["muted"],font=("Segoe UI",7)).pack(anchor="w",padx=20,pady=(0,26))
        self.nav={}
        for name,ico in [("Операции","⇄"),("Аналитика","▥"),("Накопления","◎"),("Инвестиции","◇"),("Настройки","⚙")]:
            b=tk.Button(self.sidebar,text=f"  {ico}   {name}",anchor="w",command=lambda n=name:self.show_page(n),
                bg=c["panel"],fg=c["text"],activebackground=c["panel2"],activeforeground=c["accent"],
                bd=0,font=("Segoe UI",10),padx=16,pady=12,cursor="hand2")
            b.pack(fill="x",padx=8,pady=2); self.nav[name]=b
        tk.Frame(self.sidebar,bg=c["line"],height=1).pack(fill="x",padx=17,pady=15)
        self.side_total=tk.Label(self.sidebar,text="",bg=c["panel"],fg=c["muted"],font=("Segoe UI",8),justify="left")
        self.side_total.pack(side="bottom",anchor="w",padx=18,pady=18)
        self.main=tk.Frame(self,bg=c["bg"]); self.main.pack(side="left",fill="both",expand=True,padx=27,pady=23)
        self.update_sidebar_total()

    def update_sidebar_total(self):
        inc,exp,_=self.totals()
        self.side_total.config(text=f"ДОХОДЫ   {money(inc)} ₽\nРАСХОДЫ  {money(exp)} ₽\n\nДанные хранятся локально")

    def clear(self):
        for w in self.main.winfo_children(): w.destroy()

    def heading(self,title,sub=""):
        c=self.colors
        tk.Label(self.main,text=title,bg=c["bg"],fg=c["text"],font=("Segoe UI",22,"bold")).pack(anchor="w")
        if sub: tk.Label(self.main,text=sub,bg=c["bg"],fg=c["muted"],font=("Segoe UI",9)).pack(anchor="w",pady=(3,16))

    def card(self,parent,title,value,color=None):
        c=self.colors; f=tk.Frame(parent,bg=c["panel"],highlightbackground=c["line"],highlightthickness=1)
        f.pack(side="left",fill="both",expand=True,padx=(0,10),ipady=10)
        tk.Label(f,text=title,bg=c["panel"],fg=c["muted"],font=("Segoe UI",9)).pack(anchor="w",padx=14,pady=(9,4))
        tk.Label(f,text=value,bg=c["panel"],fg=color or c["accent"],font=("Segoe UI",17,"bold")).pack(anchor="w",padx=14)

    def totals(self):
        rows=self.db.execute("SELECT kind,COALESCE(SUM(amount),0) FROM transactions GROUP BY kind").fetchall()
        d=dict(rows); i=d.get("Доход",0); e=d.get("Расход",0)
        return i,e,i-e

    def show_page(self,name):
        self.clear()
        for n,b in self.nav.items():
            b.configure(bg=self.colors["accent2"] if n==name else self.colors["panel"],
                        fg=self.colors["accent"] if n==name else self.colors["text"])
        self.page=name
        {"Операции":self.transactions,"Аналитика":self.analytics,"Накопления":self.goals,
         "Инвестиции":self.investments,"Настройки":self.settings_page}[name]()

    def make_tree(self,parent,columns,height=12):
        c=self.colors
        tree=ttk.Treeview(parent,columns=[x[0] for x in columns],show="headings",height=height)
        for key,label,width,anchor in columns:
            tree.heading(key,text=label); tree.column(key,width=width,anchor=anchor)
        tree.pack(fill="both",expand=True)
        return tree

    def transactions(self):
        c=self.colors; self.heading("Операции","Добавляй, фильтруй и редактируй доходы и расходы.")
        form=tk.Frame(self.main,bg=c["panel"],padx=12,pady=11,highlightbackground=c["line"],highlightthickness=1); form.pack(fill="x",pady=(0,12))
        self.txvars={k:tk.StringVar() for k in ("date","kind","category","amount","note")}
        self.txvars["date"].set(date.today().isoformat()); self.txvars["kind"].set("Расход")
        fields=[("Дата · ГГГГ-ММ-ДД","date",15),("Тип","kind",12),("Категория · любая","category",17),("Сумма · ₽","amount",15),("Комментарий","note",24)]
        for label,key,width in fields:
            box=tk.Frame(form,bg=c["panel"]); box.pack(side="left",padx=4)
            tk.Label(box,text=label,bg=c["panel"],fg=c["muted"],font=("Segoe UI",8)).pack(anchor="w")
            if key=="kind": w=ttk.Combobox(box,textvariable=self.txvars[key],values=["Доход","Расход"],state="readonly",width=width)
            else: w=tk.Entry(box,textvariable=self.txvars[key],bg=c["panel2"],fg=c["text"],insertbackground=c["text"],relief="flat",width=width,font=("Segoe UI",9))
            w.pack(ipady=6,pady=(4,0))
        actions=tk.Frame(form,bg=c["panel"]); actions.pack(side="left",padx=7,pady=(15,0))
        self.btn(actions,"＋ Добавить",self.add_tx,primary=True).pack(side="left",padx=2)
        self.btn(actions,"Сохранить",self.update_tx).pack(side="left",padx=2)
        self.btn(actions,"Очистить",self.clear_tx_form).pack(side="left",padx=2)
        self.btn(actions,"Удалить",self.delete_tx,danger=True).pack(side="left",padx=2)

        bar=tk.Frame(self.main,bg=c["bg"]); bar.pack(fill="x",pady=(0,8))
        tk.Label(bar,text="Показать:",bg=c["bg"],fg=c["muted"],font=("Segoe UI",9)).pack(side="left")
        self.tx_filter=tk.StringVar(value="Все")
        cb=ttk.Combobox(bar,textvariable=self.tx_filter,values=["Все","Доход","Расход"],state="readonly",width=10); cb.pack(side="left",padx=7)
        cb.bind("<<ComboboxSelected>>",lambda e:self.refresh_transactions())
        self.view_mode=tk.StringVar(value="Таблица")
        ttk.Combobox(bar,textvariable=self.view_mode,values=["Таблица","Список"],state="readonly",width=10).pack(side="right")
        self.view_mode.trace_add("write",lambda *a:self.refresh_transactions())
        self.tx_tree=self.make_tree(self.main,[("date","Дата",105,"w"),("kind","Тип",90,"w"),("category","Категория",155,"w"),("amount","Сумма, ₽",135,"e"),("note","Комментарий",360,"w")],height=13)
        self.tx_tree.bind("<<TreeviewSelect>>",self.select_tx)
        self.refresh_transactions()
        tk.Label(self.main,text="Выбери запись в таблице, чтобы изменить её. Категории вводятся вручную.",bg=c["bg"],fg=c["muted"],font=("Segoe UI",8)).pack(anchor="w",pady=8)

    def btn(self,parent,text,command,primary=False,danger=False):
        c=self.colors
        return tk.Button(parent,text=text,command=command,bg=c["accent"] if primary else c["panel2"],
            fg="#ffffff" if primary else (c["red"] if danger else c["text"]),activebackground=c["accent2"],
            activeforeground=c["text"],bd=0,padx=10,pady=7,font=("Segoe UI",8,"bold" if primary else "normal"),cursor="hand2")

    def refresh_transactions(self):
        if not hasattr(self,"tx_tree") or not self.tx_tree.winfo_exists(): return
        for item in self.tx_tree.get_children(): self.tx_tree.delete(item)
        filt=self.tx_filter.get()
        q="SELECT id,date,kind,category,amount,note FROM transactions"
        args=()
        if filt!="Все": q+=" WHERE kind=?"; args=(filt,)
        q+=" ORDER BY date DESC,id DESC"
        for r in self.db.execute(q,args):
            self.tx_tree.insert("","end",iid=str(r[0]),values=(r[1],r[2],r[3],money(r[4]),r[5] or ""))

    def clear_tx_form(self):
        if not hasattr(self,"txvars"): return
        for v in self.txvars.values(): v.set("")
        self.txvars["date"].set(date.today().isoformat()); self.txvars["kind"].set("Расход")
        self.selected_tx_id=None
        if hasattr(self,"tx_tree"):
            for x in self.tx_tree.selection(): self.tx_tree.selection_remove(x)

    def select_tx(self,event=None):
        sel=self.tx_tree.selection()
        if not sel:return
        self.selected_tx_id=int(sel[0])
        row=self.db.execute("SELECT date,kind,category,amount,note FROM transactions WHERE id=?",(self.selected_tx_id,)).fetchone()
        for k,v in zip(("date","kind","category","amount","note"),row):
            self.txvars[k].set(str(v if v is not None else ""))

    def read_tx(self):
        v={k:x.get().strip() for k,x in self.txvars.items()}
        try:
            datetime.strptime(v["date"],"%Y-%m-%d")
            amount=parse_money(v["amount"])
            if amount<=0 or not v["category"] or v["kind"] not in ("Доход","Расход"): raise ValueError()
            return v,amount
        except Exception:
            messagebox.showerror("Проверь данные","Дата: ГГГГ-ММ-ДД. Укажи тип, категорию и сумму больше нуля.")
            return None,None

    def add_tx(self):
        v,a=self.read_tx()
        if v is None:return
        self.db.execute("INSERT INTO transactions(date,kind,category,amount,note) VALUES(?,?,?,?,?)",(v["date"],v["kind"],v["category"],a,v["note"]))
        self.db.commit(); self.clear_tx_form(); self.refresh_transactions(); self.update_sidebar_total()

    def update_tx(self):
        if not self.selected_tx_id:
            messagebox.showinfo("Выбор записи","Сначала выбери операцию в таблице."); return
        v,a=self.read_tx()
        if v is None:return
        self.db.execute("UPDATE transactions SET date=?,kind=?,category=?,amount=?,note=? WHERE id=?",(v["date"],v["kind"],v["category"],a,v["note"],self.selected_tx_id))
        self.db.commit(); self.refresh_transactions(); self.update_sidebar_total()

    def delete_tx(self):
        if not self.selected_tx_id:
            messagebox.showinfo("Выбор записи","Сначала выбери операцию в таблице."); return
        if messagebox.askyesno("Удалить запись","Точно удалить выбранную операцию?"):
            self.db.execute("DELETE FROM transactions WHERE id=?",(self.selected_tx_id,)); self.db.commit()
            self.clear_tx_form(); self.refresh_transactions(); self.update_sidebar_total()

    def goals(self):
        c=self.colors; self.heading("Накопления","Финансовые цели и прогресс.")
        f=tk.Frame(self.main,bg=c["panel"],padx=12,pady=12); f.pack(fill="x",pady=(0,12))
        self.gvars=[tk.StringVar(),tk.StringVar(),tk.StringVar(value="0")]
        for label,var in zip(["Цель","Нужно накопить, ₽","Уже есть, ₽"],self.gvars):
            box=tk.Frame(f,bg=c["panel"]); box.pack(side="left",padx=6)
            tk.Label(box,text=label,bg=c["panel"],fg=c["muted"],font=("Segoe UI",8)).pack(anchor="w")
            tk.Entry(box,textvariable=var,bg=c["panel2"],fg=c["text"],relief="flat",width=23).pack(ipady=6,pady=4)
        self.btn(f,"＋ Добавить цель",self.add_goal,True).pack(side="left",padx=12,pady=(14,0))
        self.goal_list=tk.Frame(self.main,bg=c["bg"]); self.goal_list.pack(fill="both",expand=True); self.refresh_goals()

    def refresh_goals(self):
        if not hasattr(self,"goal_list") or not self.goal_list.winfo_exists():return
        for w in self.goal_list.winfo_children():w.destroy()
        for gid,title,target,saved in self.db.execute("SELECT id,title,target,saved FROM goals ORDER BY id DESC"):
            f=tk.Frame(self.goal_list,bg=self.colors["panel"],padx=14,pady=10,highlightbackground=self.colors["line"],highlightthickness=1); f.pack(fill="x",pady=5)
            pct=min(100,max(0,saved/target*100 if target else 0))
            tk.Label(f,text=title,bg=self.colors["panel"],fg=self.colors["text"],font=("Segoe UI",11,"bold")).pack(anchor="w")
            tk.Label(f,text=f"{money(saved)} ₽ из {money(target)} ₽ · {pct:.0f}%",bg=self.colors["panel"],fg=self.colors["muted"]).pack(anchor="w",pady=4)
            cv=tk.Canvas(f,height=8,bg=self.colors["panel2"],highlightthickness=0); cv.pack(fill="x",pady=4); cv.update_idletasks()
            cv.create_rectangle(0,0,max(1,cv.winfo_width()*pct/100),8,fill=self.colors["accent"],outline="")
            row=tk.Frame(f,bg=self.colors["panel"]); row.pack(anchor="e")
            self.btn(row,"＋ Пополнить",lambda x=gid:self.topup_goal(x)).pack(side="left",padx=3)
            self.btn(row,"Удалить",lambda x=gid:self.remove_goal(x),danger=True).pack(side="left",padx=3)

    def add_goal(self):
        try:
            title=self.gvars[0].get().strip(); target=parse_money(self.gvars[1].get()); saved=parse_money(self.gvars[2].get())
            if not title or target<=0 or saved<0:raise ValueError()
        except Exception:
            messagebox.showerror("Проверь данные","Укажи название, цель больше нуля и накопленную сумму.");return
        self.db.execute("INSERT INTO goals(title,target,saved) VALUES(?,?,?)",(title,target,saved));self.db.commit()
        [v.set("") for v in self.gvars];self.gvars[2].set("0");self.refresh_goals()

    def topup_goal(self,gid):
        x=simpledialog.askstring("Пополнить цель","Сумма пополнения, ₽:")
        if x is None:return
        try:a=parse_money(x); assert a>0
        except Exception:messagebox.showerror("Ошибка","Введи сумму больше нуля.");return
        self.db.execute("UPDATE goals SET saved=saved+? WHERE id=?",(a,gid));self.db.commit();self.refresh_goals()

    def remove_goal(self,gid):
        if messagebox.askyesno("Удалить","Удалить эту цель?"):
            self.db.execute("DELETE FROM goals WHERE id=?",(gid,));self.db.commit();self.refresh_goals()

    def investments(self):
        c=self.colors; self.heading("Инвестиции","Список активов и вложенных сумм. Это учёт, не расчёт доходности.")
        f=tk.Frame(self.main,bg=c["panel"],padx=12,pady=12);f.pack(fill="x",pady=(0,12))
        self.ivars=[tk.StringVar(),tk.StringVar(),tk.StringVar()]
        for label,var in zip(["Актив / облигация","Сумма, ₽","Комментарий"],self.ivars):
            b=tk.Frame(f,bg=c["panel"]);b.pack(side="left",padx=6)
            tk.Label(b,text=label,bg=c["panel"],fg=c["muted"],font=("Segoe UI",8)).pack(anchor="w")
            tk.Entry(b,textvariable=var,bg=c["panel2"],fg=c["text"],relief="flat",width=25).pack(ipady=6,pady=4)
        self.btn(f,"＋ Добавить актив",self.add_inv,True).pack(side="left",padx=12,pady=(14,0))
        self.inv_tree=self.make_tree(self.main,[("title","Актив",260,"w"),("amount","Сумма, ₽",150,"e"),("note","Комментарий",420,"w")],height=14)
        self.refresh_inv();self.btn(self.main,"Удалить выбранный актив",self.delete_inv,danger=True).pack(anchor="e",pady=8)

    def refresh_inv(self):
        if not hasattr(self,"inv_tree") or not self.inv_tree.winfo_exists():return
        for x in self.inv_tree.get_children():self.inv_tree.delete(x)
        for r in self.db.execute("SELECT id,title,amount,note FROM investments ORDER BY id DESC"):
            self.inv_tree.insert("","end",iid=str(r[0]),values=(r[1],money(r[2]),r[3] or ""))

    def add_inv(self):
        try:
            title,amount,note=[v.get().strip() for v in self.ivars]; a=parse_money(amount)
            if not title or a<=0:raise ValueError()
        except Exception:messagebox.showerror("Ошибка","Укажи актив и сумму больше нуля.");return
        self.db.execute("INSERT INTO investments(title,amount,note) VALUES(?,?,?)",(title,a,note));self.db.commit()
        [v.set("") for v in self.ivars];self.refresh_inv()

    def delete_inv(self):
        s=self.inv_tree.selection()
        if s and messagebox.askyesno("Удалить","Удалить выбранный актив?"):
            self.db.execute("DELETE FROM investments WHERE id=?",(int(s[0]),));self.db.commit();self.refresh_inv()

    def analytics(self):
        c=self.colors;self.heading("Аналитика","Выбирай любой период и категорию — фильтр можно оставить пустым.")
        bar=tk.Frame(self.main,bg=c["panel"],padx=12,pady=10);bar.pack(fill="x",pady=(0,12))
        self.afrom=tk.StringVar(value=date.today().replace(day=1).isoformat())
        self.ato=tk.StringVar(value=date.today().isoformat())
        self.acat=tk.StringVar(value="Все категории")
        self.akind=tk.StringVar(value="Все")
        self.compare_from=tk.StringVar(value=(date.today().replace(day=1)-timedelta(days=1)).replace(day=1).isoformat())
        self.compare_to=tk.StringVar(value=(date.today().replace(day=1)-timedelta(days=1)).isoformat())
        for label,var,width in [("С даты",self.afrom,12),("По дату",self.ato,12),("Категория",self.acat,20),("Тип",self.akind,10)]:
            box=tk.Frame(bar,bg=c["panel"]);box.pack(side="left",padx=5)
            tk.Label(box,text=label,bg=c["panel"],fg=c["muted"],font=("Segoe UI",8)).pack(anchor="w")
            if label=="Категория":
                cats=["Все категории"]+[r[0] for r in self.db.execute("SELECT DISTINCT category FROM transactions ORDER BY category")]
                w=ttk.Combobox(box,textvariable=var,values=cats,width=width)
            elif label=="Тип":w=ttk.Combobox(box,textvariable=var,values=["Все","Доход","Расход"],state="readonly",width=width)
            else:w=tk.Entry(box,textvariable=var,bg=c["panel2"],fg=c["text"],relief="flat",width=width)
            w.pack(ipady=5,pady=3)
        self.btn(bar,"Применить",self.refresh_analytics,True).pack(side="left",padx=8,pady=(13,0))
        compare=tk.Frame(self.main,bg=c["panel"],padx=12,pady=9);compare.pack(fill="x",pady=(0,12))
        tk.Label(compare,text="Сравнить с периодом:",bg=c["panel"],fg=c["muted"],font=("Segoe UI",8)).pack(side="left",padx=(0,8))
        for label,var in [("С",self.compare_from),("По",self.compare_to)]:
            tk.Label(compare,text=label,bg=c["panel"],fg=c["muted"]).pack(side="left")
            tk.Entry(compare,textvariable=var,bg=c["panel2"],fg=c["text"],relief="flat",width=12).pack(side="left",padx=5,ipady=4)
        self.btn(compare,"Сравнить",self.refresh_analytics).pack(side="left",padx=8)
        self.analytics_body=tk.Frame(self.main,bg=c["bg"]);self.analytics_body.pack(fill="both",expand=True)
        self.refresh_analytics()

    def query_period(self,start,end,category,kind):
        q="SELECT kind,COALESCE(SUM(amount),0) FROM transactions WHERE date BETWEEN ? AND ?"
        args=[start,end]
        if category and category!="Все категории":q+=" AND category=?";args.append(category)
        if kind!="Все":q+=" AND kind=?";args.append(kind)
        q+=" GROUP BY kind"
        d=dict(self.db.execute(q,args).fetchall())
        return d.get("Доход",0),d.get("Расход",0)

    def refresh_analytics(self):
        if not hasattr(self,"analytics_body") or not self.analytics_body.winfo_exists():return
        for w in self.analytics_body.winfo_children():w.destroy()
        try:
            start,end=self.afrom.get().strip(),self.ato.get().strip()
            datetime.strptime(start,"%Y-%m-%d");datetime.strptime(end,"%Y-%m-%d")
            if start>end:raise ValueError()
            cat=self.acat.get().strip() or "Все категории";kind=self.akind.get()
            inc,exp=self.query_period(start,end,cat,kind)
            pstart,pend=self.compare_from.get().strip(),self.compare_to.get().strip()
            datetime.strptime(pstart,"%Y-%m-%d");datetime.strptime(pend,"%Y-%m-%d")
            if pstart>pend:raise ValueError()
            pi,pe=self.query_period(pstart,pend,cat,kind)
        except Exception:
            tk.Label(self.analytics_body,text="Проверь даты: используй формат ГГГГ-ММ-ДД, начало не позже конца.",bg=self.colors["bg"],fg=self.colors["red"]).pack(anchor="w");return
        row=tk.Frame(self.analytics_body,bg=self.colors["bg"]);row.pack(fill="x",pady=5)
        self.card(row,"Доходы",money(inc)+" ₽",self.colors["accent"])
        self.card(row,"Расходы",money(exp)+" ₽",self.colors["red"])
        self.card(row,"Баланс",money(inc-exp)+" ₽",self.colors["accent"] if inc>=exp else self.colors["red"])
        row2=tk.Frame(self.analytics_body,bg=self.colors["bg"]);row2.pack(fill="x",pady=5)
        self.card(row2,"Доходы · период сравнения",money(pi)+" ₽",self.colors["accent"])
        self.card(row2,"Расходы · период сравнения",money(pe)+" ₽",self.colors["red"])
        self.card(row2,"Разница баланса",money((inc-exp)-(pi-pe))+" ₽",self.colors["accent"] if (inc-exp)>=(pi-pe) else self.colors["red"])
        tk.Label(self.analytics_body,text=f"Основной период: {start} — {end}     Сравнение: {pstart} — {pend}     Категория: {cat}     Тип: {kind}",bg=self.colors["bg"],fg=self.colors["muted"],font=("Segoe UI",8)).pack(anchor="w",pady=8)
        detail=self.make_tree(self.analytics_body,[("period","Период",230,"w"),("income","Доходы, ₽",170,"e"),("expense","Расходы, ₽",170,"e"),("balance","Баланс, ₽",170,"e")],height=4)
        detail.insert("","end",values=("Основной",money(inc),money(exp),money(inc-exp)))
        detail.insert("","end",values=("Сравнение",money(pi),money(pe),money(pi-pe)))

    def settings_page(self):
        c=self.colors;self.heading("Настройки","Оформление, резервные копии и перенос данных.")
        box=tk.Frame(self.main,bg=c["panel"],padx=16,pady=16,highlightbackground=c["line"],highlightthickness=1);box.pack(fill="x",pady=6)
        tk.Label(box,text="Тема оформления",bg=c["panel"],fg=c["text"],font=("Segoe UI",12,"bold")).pack(anchor="w")
        self.theme_var=tk.StringVar(value=self.theme_name)
        ttk.Combobox(box,textvariable=self.theme_var,values=list(THEMES),state="readonly",width=28).pack(anchor="w",pady=8)
        self.btn(box,"Применить тему",self.apply_theme,True).pack(anchor="w")
        box2=tk.Frame(self.main,bg=c["panel"],padx=16,pady=16,highlightbackground=c["line"],highlightthickness=1);box2.pack(fill="x",pady=10)
        tk.Label(box2,text="Данные и резервные копии",bg=c["panel"],fg=c["text"],font=("Segoe UI",12,"bold")).pack(anchor="w")
        tk.Label(box2,text=f"Файл базы данных: {DB_PATH}",bg=c["panel"],fg=c["muted"],font=("Segoe UI",8),wraplength=850,justify="left").pack(anchor="w",pady=7)
        row=tk.Frame(box2,bg=c["panel"]);row.pack(anchor="w")
        self.btn(row,"Сохранить резервную копию",self.backup,True).pack(side="left",padx=(0,8))
        self.btn(row,"Экспорт операций CSV",self.export_csv).pack(side="left")
        tk.Label(box2,text="Для переноса на другой ПК скопируй папку MyFinance_Data вместе с MyFinance.exe. При обновлении заменяй только EXE — папку с данными не удаляй.",bg=c["panel"],fg=c["muted"],font=("Segoe UI",9),wraplength=900,justify="left").pack(anchor="w",pady=(12,0))

    def apply_theme(self):
        name=self.theme_var.get()
        if name not in THEMES:return
        self.save_setting("theme",name)
        messagebox.showinfo("Тема сохранена","Тема применится после перезапуска приложения.")
        self.theme_name=name

    def export_csv(self):
        path=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv")],initialfile="my_finance_operations.csv")
        if not path:return
        with open(path,"w",newline="",encoding="utf-8-sig") as f:
            w=csv.writer(f,delimiter=";");w.writerow(["Дата","Тип","Категория","Сумма","Комментарий"])
            w.writerows(self.db.execute("SELECT date,kind,category,amount,note FROM transactions ORDER BY date,id"))
        messagebox.showinfo("Готово","Операции экспортированы в CSV.")

    def backup(self):
        path=filedialog.asksaveasfilename(defaultextension=".db",filetypes=[("SQLite","*.db")],initialfile="my_finance_backup.db")
        if not path:return
        self.db.commit();shutil.copy2(DB_PATH,path);messagebox.showinfo("Готово","Резервная копия сохранена.")

    def close(self):
        self.db.commit();self.db.close();self.destroy()

if __name__=="__main__":
    App().mainloop()
