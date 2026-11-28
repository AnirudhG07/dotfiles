// Popup terminal: a command runs in a floating terminal window over the layout, like tmux's display-popup.
// It closes itself when the program exits (the overlay ends with its terminal) or with the title bar's ✕.
//
// Keys (keys.json) send "<mod>.<name>": "cmd-/": "popup-term.shell", "cmd-g": "popup-term.lazygit", "cmd-y": "popup-term.yazi".
//
// ⌘/ is a drop-down terminal (like Ghostty's quick terminal): hiding it only closes the window, the shell keeps
// running, and ⌘/ brings the same one back. It has tabs: "Local" (this computer, where it always opens) and,
// when the focused terminal is on another Herdr machine or running ssh, one for that host, also kept alive.
// ⌘. or a click on a tab switches. The shells are named core terminals (popup-local, popup-ssh-*, popup-shell
// on a machine), so they outlive a mod reload too; typing `exit` ends one and the next ⌘/ starts it fresh.
// Clicking a machine's "needs login" in the sidebar (the spaces-plus mod) opens `hc machine login` for it here;
// `herdr-app do popup-term.login` does the same for the first machine that needs one.
//
// Edit POPUPS below to add one. It needs a zero-size block in the layout so it is always alive:
//   { "id": "popup-term", "type": "block", "size": { "px": 0 }, "content": { "mod": "popup-term" } }

import { View, div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { exec, focused, home, nextCommand, openOverlay, closeOverlay, props, run, shared, setShared, spaces, terminals, theme, notify } from "herdr";

// name -> { argv: program + args (omit: the default shell), title, w, h: share of the window }
const POPUPS = {
  lazygit: { argv: ["lazygit"], title: "lazygit", w: 0.9, h: 0.9 },
  yazi: { argv: ["yazi"], title: "yazi", w: 0.9, h: 0.9 },
};

export default class PopupTerm extends View {
  init(_props, cx) {
    // The overlay's title-bar copy has props.bar and only draws.
    if (props()?.bar) return;
    cx.spawn(async (cx) => {
      for (;;) {
        const name = (await nextCommand()).trim();
        // Touching cx is what ends this loop when the mod is saved and reloaded: otherwise the old build
        // keeps waiting here and answers keys with its old list.
        cx.notify();
        if (name === "login") {
          const machine = shared("popup-term.login");
          setShared("popup-term.login", null);
          await this.login(machine, cx);
          continue;
        }
        if (name === "shell") {
          await this.quick(cx);
          continue;
        }
        if (name === "tab") {
          // A click on the quick terminal's tab bar: shared "popup-term.tab" = the tab's index.
          const n = shared("popup-term.tab");
          setShared("popup-term.tab", null);
          if (this.q && this.quickShown() && n !== this.q.active && this.q.tabs[n]) await this.showQuick(this.q.tabs, n, cx);
          continue;
        }
        if (name === "next") {
          await this.quickNext(cx);
          continue;
        }
        const spec = POPUPS[name];
        if (!spec) {
          notify({ title: "Popup terminal", body: `no popup named "${name}"`, level: "error" });
          continue;
        }
        // The same key again closes its popup.
        const up = this.up?.[name];
        if (up && terminals().some((t) => t.address === up.address && t.state === "live")) {
          run("terminal.kill", { terminal: up.address });
          closeOverlay(up.id);
          continue;
        }
        await this.open(name, spec, cx);
      }
    });
  }

  // `hc machine login <machine>` in a popup: it asks for the password (or code) and the machine comes back.
  // Opened only on request: clicking "needs login" in the sidebar (spaces-plus) sets shared "popup-term.login"
  // to the machine and sends popup-term.login. With no machine given, the first one that needs a login.
  async login(machine, cx) {
    const up = this.up?.login;
    if (up && terminals().some((t) => t.address === up.address && t.state === "live")) {
      run("terminal.kill", { terminal: up.address });
      closeOverlay(up.id);
    }
    if (!machine) {
      try {
        const r = await exec("hc", ["machine", "ls", "--json"]);
        machine = (JSON.parse(r.stdout).machines ?? []).find((m) => m.state === "needs_login")?.name;
      } catch {}
      if (!machine) {
        notify({ title: "Log in", body: "no machine needs a login", level: "info" });
        return;
      }
    }
    const script =
      'echo "Logging in to $1"; echo; ' +
      'if hc machine login "$1"; then echo; echo "logged in."; sleep 1; ' +
      'else echo; echo "login did not finish. Press Enter to close."; read _; fi';
    await this.open("login", { local: true, title: `Log in: ${machine}`, w: 0.55, h: 0.45, argv: ["sh", "-c", script, "sh", machine] }, cx);
  }

  // Where the popup should run, from the terminal that has focus:
  //  - a space on another Herdr machine: `hc run --on <machine>`, in that terminal's folder there;
  //  - a local terminal running ssh: the same ssh, with -t, running the program (a remote folder is not
  //    known from here, so it starts in the remote home);
  //  - otherwise: this computer, in the terminal's folder.
  async target() {
    const f = focused();
    const machine = spaces().find((s) => s.id === f?.space)?.machine || null;
    const out = { machine, cwd: f?.cwd || (machine ? null : home()), ssh: null };
    if (machine || !f?.terminal) return out;
    try {
      const r = await exec("hc", ["get", f.terminal]);
      const fg = JSON.parse(r.stdout)?.foreground;
      if (fg?.argv?.[0]?.split("/").pop() === "ssh") out.ssh = fg.argv.slice(1);
    } catch {}
    return out;
  }

  async open(name, spec, cx) {
    const { machine, cwd, ssh } = spec.local ? { machine: null, cwd: home(), ssh: null } : await this.target();
    const args = ["run", "--bg", "--json", "--no-parent", "--rm"];
    if (machine) args.push("--on", machine);
    if (cwd && !ssh) args.push("--cwd", cwd);
    // Far side (an ssh session, or a Herdr machine): a login+interactive shell so PATH has yazi, lazygit and
    // friends, and a message that stays for a few seconds if the program isn't installed there.
    const remote = spec.argv
      ? `exec "$SHELL" -lic '${spec.argv.join(" ")} || { echo; echo "${spec.argv[0]}: not installed on this host"; sleep 4; }'`
      : null;
    if (ssh) {
      args.push("--", "ssh", "-t", ...ssh.filter((a) => a !== "-t"), ...(remote ? [remote] : []));
    } else if (machine && remote) {
      args.push("--", "sh", "-c", remote);
    } else if (spec.argv) {
      args.push("--", ...spec.argv);
    }
    const r = await exec("hc", args);
    let address = null;
    try { address = JSON.parse(r.stdout).address; } catch {}
    if (r.code !== 0 || !address) {
      notify({ title: `Popup terminal: ${name}`, body: (r.stderr || r.stdout || "could not start").trim().slice(0, 200), level: "error" });
      return;
    }
    // A modal dialog, not a window: a window never takes the keyboard (q and Esc would go to the pane below,
    // and pane.focus can't reach an overlay's terminal), a dialog hands its keys and Esc to the terminal.
    // Modal so a stray click beside it doesn't close it and leave its program running.
    const id = openOverlay({
      kind: "dialog",
      modal: true,
      width: spec.w,
      height: spec.h,
      layout: {
        type: "column",
        children: [
          { type: "block", size: { px: 30 }, content: { mod: "popup-term", props: { bar: true, title: spec.title, terminal: address } } },
          { type: "block", content: { terminal: address } },
        ],
      },
    });
    (this.up ??= {})[name] = { id, address };
  }


  // ---- ⌘/ quick terminal ----------------------------------------------------------------------------

  // Is the quick terminal's window on screen? Its bar copy keeps shared "popup-term.quick" = its overlay id
  // while it lives (it closes itself when its terminal ends, or on a layout switch).
  quickShown() {
    const id = shared("popup-term.quick");
    return id && this.q?.id === id ? id : null;
  }

  hideQuick() {
    const id = this.quickShown() ?? this.q?.id;
    if (id) closeOverlay(id);
    setShared("popup-term.quick", null);
    if (this.q) this.q.id = null;
  }

  // A live terminal with this name (and, for another machine, on it).
  findNamed(name, machine) {
    return terminals().find(
      (t) => t.name === name && t.state === "live" && (machine ? String(t.address).startsWith(machine + "/") : !String(t.address).includes("/")),
    )?.address;
  }

  async startNamed(name, args) {
    const r = await exec("hc", ["run", "--bg", "--json", "--no-parent", "--rm", "--name", name, ...args]);
    try {
      const a = JSON.parse(r.stdout).address;
      if (r.code === 0 && a) return a;
    } catch {}
    notify({ title: "Quick terminal", body: (r.stderr || r.stdout || "could not start").trim().slice(0, 200), level: "error" });
    return null;
  }

  // The tabs for where focus is now: Local first, then the host the focused terminal is on (if any).
  async quickTabs() {
    const { machine, cwd, ssh } = await this.target();
    const tabs = [{ key: "local", title: "Local", name: "popup-local", args: ["--cwd", machine || ssh ? home() : cwd || home()] }];
    if (machine) {
      tabs.push({ key: "m:" + machine, title: machine, name: "popup-shell", machine, args: ["--on", machine, ...(cwd ? ["--cwd", cwd] : [])] });
    } else if (ssh) {
      const id = "popup-ssh-" + hash(ssh.join(" "));
      tabs.push({ key: id, title: "ssh " + sshHost(ssh), name: id, args: ["--", "ssh", ...ssh] });
    }
    return tabs;
  }

  async addressOf(tab) {
    return this.findNamed(tab.name, tab.machine) ?? (await this.startNamed(tab.name, tab.args));
  }

  // ⌘/: hide if shown, else show on Local (with the current host's tab beside it).
  async quick(cx) {
    if (this.quickShown()) return this.hideQuick();
    const tabs = await this.quickTabs();
    await this.showQuick(tabs, 0, cx);
  }

  // ⌘.: next tab when shown; when hidden, open straight on the host's tab.
  async quickNext(cx) {
    if (this.quickShown()) {
      const { tabs, active } = this.q;
      if (tabs.length > 1) await this.showQuick(tabs, (active + 1) % tabs.length, cx);
      return;
    }
    const tabs = await this.quickTabs();
    await this.showQuick(tabs, tabs.length - 1, cx);
  }

  async showQuick(tabs, active, cx) {
    const address = await this.addressOf(tabs[active]);
    if (!address) return;
    const prev = this.q?.id;
    const id = openOverlay({
      kind: "dialog",
      modal: true,
      width: 0.75,
      height: 0.75,
      layout: {
        type: "column",
        children: [
          {
            type: "block",
            size: { px: 30 },
            content: { mod: "popup-term", props: { bar: true, quick: true, tabs: tabs.map((t) => t.title), active, terminal: address } },
          },
          { type: "block", content: { terminal: address } },
        ],
      },
    });
    this.q = { id, tabs, active };
    setShared("popup-term.quick", id);
    if (prev && prev !== id) closeOverlay(prev);
    cx.notify();
  }

  // The quick terminal's bar: forget the window when it goes (its terminal ended, a layout switch, ...).
  async close() {
    const p = props() ?? {};
    if (p.bar && p.quick && shared("popup-term.quick") === p.overlay) setShared("popup-term.quick", null);
  }

  render() {
    const p = props() ?? {};
    if (!p.bar) return div();
    const t = theme();
    if (p.quick) return this.renderQuickBar(p, t);
    return h_flex()
      .size_full()
      .px(12)
      .items_center()
      .bg(t.surface)
      .border_b(1)
      .border_color(t.border)
      .text_size(12)
      .child(div().flex_1().truncate().font_semibold().text_color(t.foreground).child(p.title ?? ""))
      .child(
        div()
          .id("close")
          .px(8)
          .py(2)
          .rounded(5)
          .text_color(t.muted)
          .cursor_pointer()
          .hover((s) => s.bg(t.hover).text_color(t.foreground))
          .on_mouse_down("left", (_e, cx) => cx.stop_propagation())
          .on_click((_e, cx) => {
            cx.stop_propagation();
            run("terminal.kill", { terminal: p.terminal });
            closeOverlay(p.overlay);
          })
          .child("✕"),
      );
  }

  renderQuickBar(p, t) {
    const tab = (title, i) => {
      const on = i === p.active;
      let d = div()
        .id("tab" + i)
        .px(10)
        .py(3)
        .rounded(5)
        .cursor_pointer()
        .text_color(on ? t.foreground : t.muted);
      if (on) d = d.bg(t.hover).font_semibold();
      return d
        .hover((s) => s.bg(t.hover).text_color(t.foreground))
        .on_mouse_down("left", (_e, cx) => cx.stop_propagation())
        .on_click((_e, cx) => {
          cx.stop_propagation();
          if (on) return;
          setShared("popup-term.tab", i);
          run("popup-term.tab");
        })
        .child(title);
    };
    const row = h_flex().flex_1().gap(4).items_center();
    (p.tabs ?? []).forEach((title, i) => row.child(tab(title, i)));
    return h_flex()
      .size_full()
      .px(8)
      .items_center()
      .bg(t.surface)
      .border_b(1)
      .border_color(t.border)
      .text_size(12)
      .child(row)
      .child(div().text_color(t.muted).child((p.tabs?.length ?? 0) > 1 ? "⌘. switch · ⌘/ hide" : "⌘/ hide"));
  }
}

// Short stable id for an ssh command line (terminal names allow a-z 0-9 - _).
function hash(str) {
  let h = 5381;
  for (let i = 0; i < str.length; i++) h = ((h * 33) ^ str.charCodeAt(i)) >>> 0;
  return h.toString(36).slice(0, 8);
}

// The host in an ssh argv: the first word that isn't an option or an option's value.
function sshHost(argv) {
  const withValue = new Set("BbcDEeFIiJLlmOoPpQRSWw".split(""));
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--") return argv[i + 1] ?? "";
    if (a.startsWith("-")) {
      if (a.length === 2 && withValue.has(a[1])) i++;
      continue;
    }
    return a;
  }
  return "";
}
