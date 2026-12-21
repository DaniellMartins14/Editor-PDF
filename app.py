import os
import fitz
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path

class PDFManager:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF Manager Local")
        self.root.geometry("1000x700")
        self.root.minsize(850, 600)
        self.items = []  # (pdf_path, page_index)
        self.pdf_cache = {}

        top = tk.Frame(root, bg="#202124", height=55)
        top.pack(fill="x")
        tk.Label(top, text="PDF Manager Local", fg="white", bg="#202124",
                 font=("Segoe UI", 16, "bold")).pack(side="left", padx=15, pady=12)

        for text, cmd in [
            ("Adicionar PDF", self.add_pdf),
            ("Excluir selecionadas", self.delete_selected),
            ("Girar", self.rotate_selected),
            ("Separar selecionadas", self.extract_selected),
            ("Exportar PDF", self.export_pdf),
            ("Limpar", self.clear),
        ]:
            tk.Button(top, text=text, command=cmd).pack(side="left", padx=4, pady=12)

        info = tk.Label(root, text="Ctrl+clique para selecionar várias páginas • Arraste páginas para reordenar",
                        anchor="w")
        info.pack(fill="x", padx=15, pady=(10, 5))

        outer = tk.Frame(root)
        outer.pack(fill="both", expand=True, padx=15, pady=5)

        self.canvas = tk.Canvas(outer, bg="#eeeeee")
        self.scroll = tk.Scrollbar(outer, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.frame = tk.Frame(self.canvas, bg="#eeeeee")
        self.win = self.canvas.create_window((0,0), window=self.frame, anchor="nw")
        self.frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self.resize_inner)

        self.status = tk.Label(root, text="Nenhum PDF carregado.", anchor="w")
        self.status.pack(fill="x", padx=15, pady=8)

        self.selected = set()
        self.drag_index = None

    def resize_inner(self, event):
        self.canvas.itemconfig(self.win, width=event.width)

    def add_pdf(self):
        paths = filedialog.askopenfilenames(
            title="Selecionar PDFs",
            filetypes=[("PDF", "*.pdf")]
        )
        if not paths:
            return
        for path in paths:
            try:
                doc = fitz.open(path)
                self.pdf_cache[path] = doc
                for i in range(len(doc)):
                    self.items.append((path, i, 0))
            except Exception as e:
                messagebox.showerror("Erro", f"Não foi possível abrir:\n{path}\n\n{e}")
        self.selected.clear()
        self.render()

    def render(self):
        for w in self.frame.winfo_children():
            w.destroy()

        cols = max(1, self.canvas.winfo_width() // 150)
        thumbs = []
        for idx, (path, page_no, rotation) in enumerate(self.items):
            doc = self.pdf_cache[path]
            page = doc[page_no]
            pix = page.get_pixmap(matrix=fitz.Matrix(0.55,0.55), alpha=False)
            from PIL import Image, ImageTk
            import io
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            img.thumbnail((120, 150))
            photo = ImageTk.PhotoImage(img)
            thumbs.append(photo)

            row, col = divmod(idx, cols)
            bg = "#cfe3ff" if idx in self.selected else "white"
            cell = tk.Frame(self.frame, bg=bg, bd=1, relief="solid")
            cell.grid(row=row*2, column=col, padx=8, pady=8, sticky="n")

            lab = tk.Label(cell, image=photo, bg=bg)
            lab.image = photo
            lab.pack(padx=8, pady=6)

            name = Path(path).name
            tk.Label(cell, text=f"{idx+1} • pág. {page_no+1}",
                     bg=bg, font=("Segoe UI", 9, "bold")).pack()
            tk.Label(cell, text=name[:18], bg=bg, fg="#555",
                     font=("Segoe UI", 8)).pack(padx=5, pady=(0,5))

            for widget in (cell, lab):
                widget.bind("<Button-1>", lambda e, i=idx: self.click_page(i, e))
                widget.bind("<B1-Motion>", lambda e, i=idx: self.drag_motion(i, e))
                widget.bind("<ButtonRelease-1>", lambda e, i=idx: self.drop_page(i, e))

        self.status.config(text=f"{len(self.items)} página(s) no projeto.")

    def click_page(self, idx, event):
        if event.state & 0x0004:  # Ctrl
            if idx in self.selected: self.selected.remove(idx)
            else: self.selected.add(idx)
        else:
            self.selected = {idx}
        self.render()

    def drag_motion(self, idx, event):
        self.drag_index = idx

    def drop_page(self, idx, event):
        if self.drag_index is None or self.drag_index == idx:
            self.drag_index = None
            return
        src = self.drag_index
        item = self.items.pop(src)
        target = idx if src < idx else idx
        self.items.insert(target, item)
        self.selected.clear()
        self.drag_index = None
        self.render()

    def delete_selected(self):
        if not self.selected:
            messagebox.showinfo("Excluir", "Selecione uma ou mais páginas.")
            return
        self.items = [x for i,x in enumerate(self.items) if i not in self.selected]
        self.selected.clear()
        self.render()

    def rotate_selected(self):
        if not self.selected:
            messagebox.showinfo("Girar", "Selecione uma ou mais páginas.")
            return
        new=[]
        for i,(path,pageno,rot) in enumerate(self.items):
            new.append((path,pageno,(rot+90)%360 if i in self.selected else rot))
        self.items=new
        self.render()

    def extract_selected(self):
        if not self.selected:
            messagebox.showinfo("Separar", "Selecione as páginas que deseja extrair.")
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf",
                                            filetypes=[("PDF","*.pdf")],
                                            title="Salvar páginas selecionadas")
        if not out: return
        try:
            result=fitz.open()
            for i in sorted(self.selected):
                path,pageno,rot=self.items[i]
                result.insert_pdf(self.pdf_cache[path], from_page=pageno, to_page=pageno)
                if rot:
                    result[-1].set_rotation(rot)
            result.save(out)
            result.close()
            messagebox.showinfo("Concluído", f"PDF criado em:\n{out}")
        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def export_pdf(self):
        if not self.items:
            messagebox.showinfo("Exportar", "Adicione pelo menos um PDF.")
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf",
                                            filetypes=[("PDF","*.pdf")],
                                            title="Salvar PDF final")
        if not out: return
        try:
            result=fitz.open()
            for path,pageno,rot in self.items:
                result.insert_pdf(self.pdf_cache[path], from_page=pageno, to_page=pageno)
                if rot:
                    result[-1].set_rotation(rot)
            result.save(out)
            result.close()
            messagebox.showinfo("Concluído", f"PDF exportado em:\n{out}")
        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def clear(self):
        self.items.clear()
        self.selected.clear()
        self.render()

if __name__ == "__main__":
    root=tk.Tk()
    PDFManager(root)
    root.mainloop()
