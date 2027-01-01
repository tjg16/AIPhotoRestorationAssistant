"""Local-only review desk. No HTTP, browser, saved previews or default approval."""

from PIL import Image, ImageOps


def decide(source, decoded, report):
    import tkinter as tk
    from tkinter import ttk
    from PIL import ImageTk

    root = tk.Tk()
    approved = False
    root.title("Photo restoration  ·  Review one photograph")
    w = min(680, (root.winfo_screenwidth() - 90) // 2)
    h = min(770, root.winfo_screenheight() - 260)
    images = [Image.fromarray(p) for p in (source, decoded)]
    focus = report["stages"].get("focus")
    gray = tk.BooleanVar(value=False)
    zoom = tk.BooleanVar(value=False)

    def done(value):
        nonlocal approved
        approved = value
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", lambda: done(False))
    root.bind("<Escape>", lambda e: done(False))
    area = ttk.Frame(root, padding=14)
    area.pack()
    ttk.Label(area, text=report["source"], font=("Helvetica", 16, "bold")).grid(
        row=0, column=0, columnspan=2
    )
    ttk.Label(area, text=", ".join(report["reasons"]), wraplength=w * 2 - 20).grid(
        row=1, column=0, columnspan=2, pady=8
    )
    panes = []
    for index, name in enumerate(("Original after alignment", "Restored JPEG")):
        ttk.Label(area, text=name).grid(row=2, column=index)
        pane = tk.Canvas(
            area, width=w, height=h, background="#20252a", highlightthickness=0
        )
        pane.grid(row=3, column=index, padx=2, pady=6)
        panes.append(pane)

    def draw():
        for img, pane in zip(images, panes):
            pic = img
            if focus and zoom.get():
                pic = pic.crop(
                    tuple(
                        round(v * pic.size[i % 2] / images[0].size[i % 2])
                        for i, v in enumerate(focus)
                    )
                )
            if gray.get():
                pic = ImageOps.grayscale(pic)
            pane.photo = ImageTk.PhotoImage(ImageOps.contain(pic, (w, h)))
            pane.delete("all")
            pane.create_image(w // 2, h // 2, image=pane.photo)

    controls = ttk.Frame(area)
    controls.grid(row=4, column=0, columnspan=2)
    if focus:
        ttk.Checkbutton(
            controls, text="Inspect flagged area", variable=zoom, command=draw
        ).pack(side="left")
    ttk.Checkbutton(controls, text="Grayscale", variable=gray, command=draw).pack(
        side="left"
    )
    ttk.Button(controls, text="Leave pending", command=lambda: done(False)).pack(
        side="left", padx=18
    )
    ttk.Button(
        controls, text="Reviewed, save one JPG", command=lambda: done(True)
    ).pack(side="left")
    draw()
    root.mainloop()
    return approved


def pair(source, decoded, focus):
    result = Image.new("RGB", (768, 384), (36, 36, 36))
    for i, img in enumerate((source, decoded)):
        p = Image.fromarray(img)
        if focus:
            p = p.crop(
                tuple(
                    round(v * p.size[n % 2] / source.shape[1 - n % 2])
                    for n, v in enumerate(focus)
                )
            )
        p = ImageOps.contain(p, (380, 380))
        result.paste(p, (i * 384 + (384 - p.width) // 2, (384 - p.height) // 2))
    return result
