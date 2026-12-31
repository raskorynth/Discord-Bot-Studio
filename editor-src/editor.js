import { basicSetup } from "codemirror";
import { EditorView, keymap } from "@codemirror/view";
import { EditorState } from "@codemirror/state";
import { python, pythonLanguage } from "@codemirror/lang-python";
import { indentUnit } from "@codemirror/language";
import { indentWithTab, undo, redo, indentMore, indentLess } from "@codemirror/commands";
import { setDiagnostics, lintGutter } from "@codemirror/lint";
import { startCompletion } from "@codemirror/autocomplete";
import { oneDark } from "@codemirror/theme-one-dark";
import api from "./api.json";

function discordMembers(context) {
  const match = context.matchBefore(/\b\w+\.\w*/);
  if (!match) return null;
  const [owner] = match.text.split(".");
  const list = api[owner];
  if (!list) return null;
  return { from: match.from + owner.length + 1, options: list.map((label) => ({ label, type: "property" })), validFor: /^\w*$/ };
}

window.createEditor = (parent, doc, isPython, onChange) => {
  const extensions = [
    basicSetup, oneDark, lintGutter(), keymap.of([indentWithTab]), indentUnit.of("    "),
    EditorView.updateListener.of((u) => { if (u.docChanged) onChange(); }),
    EditorView.theme({ "&": { height: "100%", fontSize: "13px" }, ".cm-scroller": { fontFamily: "monospace" } }),
    EditorView.contentAttributes.of({ autocapitalize: "off", autocorrect: "off", spellcheck: "false" }),
  ];
  if (isPython) extensions.push(python(), pythonLanguage.data.of({ autocomplete: discordMembers }));
  const view = new EditorView({ state: EditorState.create({ doc, extensions }), parent });
  return {
    text: () => view.state.doc.toString(),
    destroy: () => view.destroy(),
    insert(value, back = 0) {
      const { from, to } = view.state.selection.main;
      view.dispatch({ changes: { from, to, insert: value }, selection: { anchor: from + value.length - back }, scrollIntoView: true });
      view.focus();
    },
    command(name) {
      ({ undo, redo, indent: indentMore, dedent: indentLess, complete: startCompletion })[name](view);
      view.focus();
    },
    showError(error) {
      let diagnostics = [];
      if (error) {
        const line = view.state.doc.line(Math.min(Math.max(error.line, 1), view.state.doc.lines));
        const from = Math.min(line.from + Math.max(error.col - 1, 0), line.to);
        diagnostics = [{ from: from === line.to ? line.from : from, to: line.to, severity: "error", message: error.message }];
      }
      view.dispatch(setDiagnostics(view.state, diagnostics));
    },
  };
};
