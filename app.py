import os
import io
import fitz
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
from PIL import Image, ImageTk


class PDFManager:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF Manager Local")
        self.root.geometry("1000x700")
        self.root.minsize(850, 600)
        self.items = []
        self.pdf_cache = {}
        self.page_widgets = []
        self.selected = set()
        self.drag_index = None
        self.drag_start = None
        self.drag_moved = False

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

        info = tk.Label(
            root,
            text="Ctrl+clique para selecionar várias páginas • Arraste uma página selecionada para mover o grupo • Olho para visualizar",
            anchor="w"
        )
        info.pack(fill="x", padx=15, pady=(10, 5))

        outer = tk.Frame(root)
        outer.pack(fill="both", expand=True, padx=15, pady=5)

        self.canvas = tk.Canvas(outer, bg="#eeeeee", highlightthickness=0)
        self.scroll = tk.Scrollbar(outer, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.frame = tk.Frame(self.canvas, bg="#eeeeee")
        self.win = self.canvas.create_window((0, 0), window=self.frame, anchor="nw")
        self.frame.bind("<Configure>", self.update_scroll_region)
        self.canvas.bind("<Configure>", self.resize_inner)
        self.canvas.bind_all("<MouseWheel>", self.on_mousewheel)
        self.canvas.bind_all("<Button-4>", self.on_mousewheel)
        self.canvas.bind_all("<Button-5>", self.on_mousewheel)

        self.status = tk.Label(root, text="Nenhum PDF carregado.", anchor="w")
        self.status.pack(fill="x", padx=15, pady=8)

    def resize_inner(self, event):
        self.canvas.itemconfigure(self.win, width=event.width)
        self.root.after_idle(self.update_scroll_region)

    def update_scroll_region(self, event=None):
        self.frame.update_idletasks()
        bbox = self.canvas.bbox(self.win)
        if bbox:
            self.canvas.configure(scrollregion=bbox)

    def on_mousewheel(self, event):
        if event.num == 4:
            self.canvas.yview_scroll(-3, "units")
        elif event.num == 5:
            self.canvas.yview_scroll(3, "units")
        else:
            self.canvas.yview_scroll(int(-event.delta / 120) * 3, "units")

    def add_pdf(self):
        paths = filedialog.askopenfilenames(
            title="Selecionar PDFs",
            filetypes=[("PDF", "*.pdf")]
        )
        if not paths:
            return
        for path in paths:
            try:
                if path not in self.pdf_cache:
                    self.pdf_cache[path] = fitz.open(path)
                doc = self.pdf_cache[path]
                for i in range(len(doc)):
                    self.items.append((path, i, 0))
            except Exception as e:
                messagebox.showerror("Erro", f"Não foi possível abrir:\n{path}\n\n{e}")
        self.selected.clear()
        self.render()

    def render(self):
        for w in self.frame.winfo_children():
            w.destroy()

        self.page_widgets = []
        available_width = max(160, self.canvas.winfo_width())
        cols = max(1, available_width // 160)

        for idx, (path, page_no, rotation) in enumerate(self.items):
            doc = self.pdf_cache[path]
            page = doc[page_no]
            pix = page.get_pixmap(matrix=fitz.Matrix(0.55, 0.55), alpha=False)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            if rotation:
                img = img.rotate(-rotation, expand=True)
            img.thumbnail((120, 150))
            photo = ImageTk.PhotoImage(img)

            row, col = divmod(idx, cols)
            bg = "#cfe3ff" if idx in self.selected else "white"
            cell = tk.Frame(self.frame, bg=bg, bd=1, relief="solid", cursor="hand2")
            cell.grid(row=row, column=col, padx=8, pady=8, sticky="n")
            cell._page_index = idx
            self.page_widgets.append(cell)

            lab = tk.Label(cell, image=photo, bg=bg, cursor="hand2")
            lab.image = photo
            lab.pack(padx=8, pady=6)

            tk.Label(
                cell, text=f"{idx + 1} • pág. {page_no + 1}",
                bg=bg, font=("Segoe UI", 9, "bold")
            ).pack()
            tk.Label(
                cell, text=Path(path).name[:18], bg=bg, fg="#555",
                font=("Segoe UI", 8)
            ).pack(padx=5, pady=(0, 3))

            eye = tk.Button(
                cell, text="◉", font=("Segoe UI Symbol", 11),
                width=3, relief="flat", cursor="hand2",
                command=lambda i=idx: self.preview_page(i)
            )
            eye.pack(pady=(0, 6))

            for widget in (cell, lab):
                widget.bind("<ButtonPress-1>", lambda e, i=idx: self.start_drag(i, e))
                widget.bind("<B1-Motion>", self.drag_motion)
                widget.bind("<ButtonRelease-1>", self.finish_drag)

        for col in range(cols):
            self.frame.grid_columnconfigure(col, weight=1, uniform="pages")
        self.status.config(text=f"{len(self.items)} página(s) no projeto.")
        self.root.after_idle(self.update_scroll_region)
        self.root.after_idle(self.canvas.update_idletasks)

    def start_drag(self, idx, event):
        self.drag_index = idx
        self.drag_start = (event.x_root, event.y_root)
        self.drag_moved = False

        if event.state & 0x0004:
            if idx in self.selected:
                self.selected.remove(idx)
            else:
                self.selected.add(idx)
        else:
            # Ao iniciar o arraste sobre uma página já selecionada,
            # mantém toda a seleção para que o grupo seja movido junto.
            if idx not in self.selected:
                self.selected = {idx}
        self.update_selection_appearance()

    def update_selection_appearance(self):
        for i, cell in enumerate(self.page_widgets):
            bg = "#cfe3ff" if i in self.selected else "white"
            cell.configure(bg=bg)
            for child in cell.winfo_children():
                if isinstance(child, tk.Label):
                    child.configure(bg=bg)

    def drag_motion(self, event):
        if self.drag_index is None or self.drag_start is None:
            return
        dx = event.x_root - self.drag_start[0]
        dy = event.y_root - self.drag_start[1]
        if abs(dx) + abs(dy) > 6:
            self.drag_moved = True
            self.root.configure(cursor="fleur")

    def finish_drag(self, event):
        if self.drag_index is None:
            return

        source = self.drag_index
        target = None
        if self.drag_moved:
            for i, cell in enumerate(self.page_widgets):
                left = cell.winfo_rootx()
                top = cell.winfo_rooty()
                right = left + cell.winfo_width()
                bottom = top + cell.winfo_height()
                if left <= event.x_root <= right and top <= event.y_root <= bottom:
                    target = i
                    break

        self.root.configure(cursor="")
        self.drag_index = None
        self.drag_start = None

        if target is not None and self.drag_moved:
            selected_indexes = sorted(self.selected)

            # Se o destino já faz parte do grupo, não há reposicionamento.
            if selected_indexes and target not in self.selected:
                moving_items = [self.items[i] for i in selected_indexes]
                selected_set = set(selected_indexes)

                remaining_items = [
                    item for i, item in enumerate(self.items)
                    if i not in selected_set
                ]

                # Ajusta o destino porque as páginas selecionadas anteriores
                # ao alvo serão removidas antes da inserção.
                insert_at = target - sum(i < target for i in selected_indexes)
                insert_at = max(0, min(insert_at, len(remaining_items)))

                self.items = (
                    remaining_items[:insert_at]
                    + moving_items
                    + remaining_items[insert_at:]
                )

                self.selected = set(
                    range(insert_at, insert_at + len(moving_items))
                )
                self.render()
            else:
                self.update_selection_appearance()
        elif self.drag_moved:
            self.render()

    def preview_page(self, idx):
        if idx < 0 || idx >= len(self.items):
            return

        viewer = tk.Toplevel(self.root)
        viewer.title("Visualizar páginas")
        viewer.configure(bg="#202124")
        viewer.attributes("-fullscreen", True)
        viewer.bind("<Escape>", lambda e: viewer.destroy())

        current_index = [idx]
        image_ref = [None]

        toolbar = tk.Frame(viewer, bg="#202124")
        toolbar.pack(fill="x")

        title_label = tk.Label(
            toolbar, text="", bg="#202124", fg="white",
            font=("Segoe UI", 12, "bold")
        )
        title_label.pack(side="left", padx=18, pady=12)

        controls = tk.Frame(toolbar, bg="#202124")
        controls.pack(side="right", padx=12)

        body = tk.Frame(viewer, bg="#303134")
        body.pack(fill="both", expand=True)
        canvas = tk.Canvas(body, bg="#303134", highlightthickness=0)
        scroll_y = tk.Scrollbar(body, orient="vertical", command=canvas.yview)
        scroll_x = tk.Scrollbar(body, orient="horizontal", command=canvas.xview)
        canvas.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")
        canvas.pack(side="left", fill="both", expand=True)

        def show_page(new_index):
            if not self.items:
                viewer.destroy()
                return

            new_index = max(0, min(new_index, len(self.items) - 1))
            current_index[0] = new_index

            path, page_no, rotation = self.items[new_index]
            page = self.pdf_cache[path][page_no]
            pix = page.get_pixmap(matrix=fitz.Matrix(1.8, 1.8), alpha=False)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            if rotation:
                img = img.rotate(-rotation, expand=True)

            available_w = max(200, canvas.winfo_width() - 30)
            available_h = max(200, canvas.winfo_height() - 30)
            scale = min(available_w / img.width, available_h / img.height, 2.0)
            display = img.resize(
                (max(1, int(img.width * scale)), max(1, int(img.height * scale))),
                getattr(Image, "Resampling", Image).LANCZOS
            )

            image_ref[0] = ImageTk.PhotoImage(display)
            canvas.delete("all")
            canvas.create_image(0, 0, image=image_ref[0], anchor="nw")
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.xview_moveto(0)
            canvas.yview_moveto(0)

            title_label.config(
                text=f"{Path(path).name} • Página {page_no + 1} • {new_index + 1} de {len(self.items)}"
            )
            previous_button.config(state="normal" if new_index > 0 else "disabled")
            next_button.config(
                state="normal" if new_index < len(self.items) - 1 else "disabled"
            )

        previous_button = tk.Button(
            controls, text="◀ Anterior",
            command=lambda: show_page(current_index[0] - 1)
        )
        previous_button.pack(side="left", padx=4)

        next_button = tk.Button(
            controls, text="Próxima ▶",
            command=lambda: show_page(current_index[0] + 1)
        )
        next_button.pack(side="left", padx=4)

        tk.Button(
            controls, text="Fechar ✕", command=viewer.destroy
        ).pack(side="left", padx=4)

        viewer.bind(
            "<Left>", lambda e: show_page(current_index[0] - 1)
        )
        viewer.bind(
            "<Right>", lambda e: show_page(current_index[0] + 1)
        )

        viewer.after(150, lambda: show_page(current_index[0]))

    def delete_selected(self):
        if not self.selected:
            messagebox.showinfo("Excluir", "Selecione uma ou mais páginas.")
            return
        self.items = [x for i, x in enumerate(self.items) if i not in self.selected]
        self.selected.clear()
        self.render()

    def rotate_selected(self):
        if not self.selected:
            messagebox.showinfo("Girar", "Selecione uma ou mais páginas.")
            return
        new = []
        for i, (path, pageno, rot) in enumerate(self.items):
            new.append((path, pageno, (rot + 90) % 360 if i in self.selected else rot))
        self.items = new
        self.render()

    def extract_selected(self):
        if not self.selected:
            messagebox.showinfo("Separar", "Selecione as páginas que deseja extrair.")
            return
        out = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            title="Salvar páginas selecionadas"
        )
        if not out:
            return
        try:
            result = fitz.open()
            for i in sorted(self.selected):
                path, pageno, rot = self.items[i]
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
        out = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            title="Salvar PDF final"
        )
        if not out:
            return
        try:
            result = fitz.open()
            for path, pageno, rot in self.items:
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
    root = tk.Tk()
    PDFManager(root)
    root.mainloop()
