import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import pandas as pd
import yfinance as yf
import os
from datetime import datetime

# 変換テーブル
TICKER_MAP = {
    'RTY1!': '^RUT',
    'BILI': 'BILI',
    'SILVER': 'SI=F',
}


class CFDTrackerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("株取引損切り監視トラッカー")
        self.root.geometry("1100x700")
        self.root.configure(bg="#f0f0f0")
        
        # データ保持用
        self.entries_data = []
        self.final_report = None
        self.total_risk_sum = 0
        self.usdjpy_rate = 0
        
        self.create_widgets()
        self.load_sample_data()
    
    def create_widgets(self):
        # === 上部：入力エリア ===
        input_frame = ttk.LabelFrame(self.root, text="銘柄データ入力", padding=10)
        input_frame.pack(fill="x", padx=10, pady=5)
        
        # 入力フィールドラベル
        labels = ["TV銘柄コード", "スプレッド", "数量", "エントリー価格", "損切(中間値)"]
        for i, label in enumerate(labels):
            ttk.Label(input_frame, text=label).grid(row=0, column=i, padx=5, pady=2)
        
        # 入力フィールド
        self.tv_ticker_entry = ttk.Entry(input_frame, width=12)
        self.tv_ticker_entry.grid(row=1, column=0, padx=5, pady=2)
        
        self.spread_entry = ttk.Entry(input_frame, width=12)
        self.spread_entry.grid(row=1, column=1, padx=5, pady=2)
        
        self.qty_entry = ttk.Entry(input_frame, width=12)
        self.qty_entry.grid(row=1, column=2, padx=5, pady=2)
        
        self.entry_price_entry = ttk.Entry(input_frame, width=12)
        self.entry_price_entry.grid(row=1, column=3, padx=5, pady=2)
        
        self.sl_mid_entry = ttk.Entry(input_frame, width=12)
        self.sl_mid_entry.grid(row=1, column=4, padx=5, pady=2)
        
        # ボタン
        btn_frame = ttk.Frame(input_frame)
        btn_frame.grid(row=1, column=5, padx=10)
        
        ttk.Button(btn_frame, text="追加", command=self.add_entry).pack(side="left", padx=2)
        ttk.Button(btn_frame, text="削除", command=self.delete_selected).pack(side="left", padx=2)
        ttk.Button(btn_frame, text="クリア", command=self.clear_all).pack(side="left", padx=2)
        
        # === 中央：入力済みデータ一覧 ===
        list_frame = ttk.LabelFrame(self.root, text="入力済み銘柄一覧", padding=10)
        list_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        # 入力データTreeview
        columns = ("ticker", "spread", "qty", "entry", "sl_mid")
        self.input_tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=5)
        
        self.input_tree.heading("ticker", text="TV銘柄")
        self.input_tree.heading("spread", text="スプレッド")
        self.input_tree.heading("qty", text="数量")
        self.input_tree.heading("entry", text="エントリー")
        self.input_tree.heading("sl_mid", text="損切(中間)")
        
        for col in columns:
            self.input_tree.column(col, width=100, anchor="center")
        
        self.input_tree.pack(fill="x", pady=5)
        
        # === 計算ボタン ===
        calc_frame = ttk.Frame(self.root)
        calc_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Button(calc_frame, text="📊 レポート計算", command=self.calculate_report, 
                   style="Accent.TButton").pack(side="left", padx=5)
        ttk.Button(calc_frame, text="💾 CSV出力", command=self.export_csv).pack(side="left", padx=5)
        
        self.rate_label = ttk.Label(calc_frame, text="為替レート: ---", font=("", 11, "bold"))
        self.rate_label.pack(side="right", padx=10)
        
        # === 下部：結果表示 ===
        result_frame = ttk.LabelFrame(self.root, text="監査レポート結果", padding=10)
        result_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        # 結果Treeview
        result_columns = ("tv", "qty", "market", "ask", "sl_buf", "jpy_invest", "max_loss", "risk_pct")
        self.result_tree = ttk.Treeview(result_frame, columns=result_columns, show="headings", height=8)
        
        headers = ["TV銘柄", "株数", "市場価格", "買値(Ask)", "損切(Buf済)", 
                   "日本円投資額", "想定最大損失", "リスク率(%)"]
        widths = [80, 80, 100, 100, 100, 120, 120, 100]
        
        for col, header, width in zip(result_columns, headers, widths):
            self.result_tree.heading(col, text=header)
            self.result_tree.column(col, width=width, anchor="e")
        
        # スクロールバー
        scrollbar = ttk.Scrollbar(result_frame, orient="vertical", command=self.result_tree.yview)
        self.result_tree.configure(yscrollcommand=scrollbar.set)
        
        self.result_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # === 総リスク表示 ===
        self.total_label = ttk.Label(self.root, text="【総リスク監査】合計損失見込: ---", 
                                      font=("", 12, "bold"), foreground="red")
        self.total_label.pack(pady=10)
    
    def add_entry(self):
        try:
            ticker = self.tv_ticker_entry.get().strip().upper()
            spread = float(self.spread_entry.get())
            qty = float(self.qty_entry.get())
            entry_price = float(self.entry_price_entry.get())
            sl_mid = float(self.sl_mid_entry.get())
            
            if not ticker:
                raise ValueError("銘柄コードを入力してください")
            
            self.entries_data.append({
                'ticker': ticker,
                'spread': spread,
                'qty': qty,
                'entry': entry_price,
                'sl_mid': sl_mid
            })
            
            self.input_tree.insert("", "end", values=(ticker, spread, qty, entry_price, sl_mid))
            self.clear_input_fields()
            
        except ValueError as e:
            messagebox.showerror("入力エラー", f"正しい数値を入力してください\n{e}")
    
    def delete_selected(self):
        selected = self.input_tree.selection()
        if not selected:
            messagebox.showwarning("選択エラー", "削除する行を選択してください")
            return
        
        for item in selected:
            idx = self.input_tree.index(item)
            self.input_tree.delete(item)
            if idx < len(self.entries_data):
                self.entries_data.pop(idx)
    
    def clear_all(self):
        self.entries_data.clear()
        for item in self.input_tree.get_children():
            self.input_tree.delete(item)
    
    def clear_input_fields(self):
        self.tv_ticker_entry.delete(0, tk.END)
        self.spread_entry.delete(0, tk.END)
        self.qty_entry.delete(0, tk.END)
        self.entry_price_entry.delete(0, tk.END)
        self.sl_mid_entry.delete(0, tk.END)
    
    def load_sample_data(self):
        """サンプルデータを読み込む"""
        sample_data = [
            {'ticker': 'RTY1!', 'spread': 0.02, 'qty': 1, 'entry': 2732.0, 'sl_mid': 2690},
            {'ticker': 'BILI', 'spread': 0.20, 'qty': 100, 'entry': 33.45, 'sl_mid': 32.2},
            {'ticker': 'SILVER', 'spread': 0.15, 'qty': 200, 'entry': 18.0, 'sl_mid': 17.0},
        ]
        
        for data in sample_data:
            self.entries_data.append(data)
            self.input_tree.insert("", "end", values=(
                data['ticker'], data['spread'], data['qty'], data['entry'], data['sl_mid']
            ))
    
    def calculate_report(self):
        if not self.entries_data:
            messagebox.showwarning("データなし", "銘柄データを入力してください")
            return
        
        try:
            # 為替レート取得
            self.root.config(cursor="wait")
            self.root.update()
            
            try:
                usdjpy = yf.Ticker("USDJPY=X").history(period="1d")['Close'].iloc[-1]
            except:
                usdjpy = 150.0  # フォールバック値
                messagebox.showwarning("為替取得エラー", "為替レートを取得できませんでした。150円で計算します。")
            
            self.usdjpy_rate = usdjpy
            self.rate_label.config(text=f"為替レート: {usdjpy:.2f}円")
            
            # 結果クリア
            for item in self.result_tree.get_children():
                self.result_tree.delete(item)
            
            data = []
            for entry in self.entries_data:
                tv_code = entry['ticker']
                yf_code = TICKER_MAP.get(tv_code, tv_code)
                
                try:
                    hist = yf.Ticker(yf_code).history(period="1d")
                    current_mkt = hist['Close'].iloc[-1] if not hist.empty else 0
                except:
                    current_mkt = 0
                
                # 計算ロジック
                actual_ask = entry['entry'] + (entry['spread'] / 2)
                buffered_sl = entry['sl_mid'] - (entry['spread'] * 0.75)
                total_jpy = actual_ask * entry['qty'] * usdjpy
                total_loss_jpy = (actual_ask - buffered_sl) * entry['qty'] * usdjpy
                risk_pct = ((actual_ask - buffered_sl) / actual_ask) * 100
                
                data.append({
                    'TV銘柄': tv_code,
                    '株数': entry['qty'],
                    '市場価格': current_mkt,
                    '買値(Ask)': actual_ask,
                    '損切(Buf済)': buffered_sl,
                    '日本円投資額': total_jpy,
                    '想定最大損失': total_loss_jpy,
                    'リスク率(%)': risk_pct
                })
                
                # Treeviewに追加
                self.result_tree.insert("", "end", values=(
                    tv_code,
                    f"{entry['qty']:,.2f}",
                    f"{current_mkt:,.2f}",
                    f"{actual_ask:,.2f}",
                    f"{buffered_sl:,.2f}",
                    f"¥{total_jpy:,.0f}",
                    f"¥{total_loss_jpy:,.0f}",
                    f"{risk_pct:.2f}%"
                ))
            
            self.final_report = pd.DataFrame(data)
            self.total_risk_sum = self.final_report['想定最大損失'].sum()
            
            self.total_label.config(text=f"【総リスク監査】合計損失見込: ¥{self.total_risk_sum:,.0f}")
            
        except Exception as e:
            messagebox.showerror("計算エラー", f"エラーが発生しました:\n{e}")
        finally:
            self.root.config(cursor="")
    
    def export_csv(self):
        if self.final_report is None or self.final_report.empty:
            messagebox.showwarning("データなし", "先にレポートを計算してください")
            return
        
        # デフォルト出力先
        default_dir = os.path.expanduser("~/Downloads/CFD_Tracker")
        if not os.path.exists(default_dir):
            os.makedirs(default_dir)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        default_filename = f"cfd_result_{timestamp}.csv"
        
        filepath = filedialog.asksaveasfilename(
            initialdir=default_dir,
            initialfile=default_filename,
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        
        if filepath:
            # フォーマット適用
            df_export = self.final_report.copy()
            
            cols_2f = ['株数', '市場価格', '買値(Ask)', '損切(Buf済)', 'リスク率(%)']
            for col in cols_2f:
                df_export[col] = df_export[col].apply(lambda x: f"{x:,.2f}")
            
            cols_0f = ['日本円投資額', '想定最大損失']
            for col in cols_0f:
                df_export[col] = df_export[col].apply(lambda x: f"{x:,.0f}")
            
            df_export.to_csv(filepath, index=False, encoding='utf-8-sig')
            messagebox.showinfo("出力完了", f"✅ CSVを出力しました:\n{os.path.basename(filepath)}")


def main():
    root = tk.Tk()
    
    # スタイル設定
    style = ttk.Style()
    style.theme_use('clam')
    
    app = CFDTrackerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()