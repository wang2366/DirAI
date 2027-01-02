// The agent's panel, which server.py adds to every index.html it serves (owner only).
(function () {
  const AGENT = document.currentScript.dataset.agent;
  let pageV = document.currentScript.dataset.v || "";   // index.html's version when sent: its line stamps hold while it matches
  const api = (path, body) => fetch("/_review/" + path, body === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json", "X-Review": "1"},
    body: JSON.stringify(Object.assign({agent: AGENT}, body)),
  }).then(r => r.json());

  const css = `
  #rv-btn{position:fixed;right:16px;bottom:16px;z-index:99999;padding:8px 14px;border-radius:20px;
    border:1px solid #888;background:#1d1d1f;color:#fff;font:600 14px system-ui;cursor:pointer}
  #rv-panel{position:fixed;right:16px;bottom:64px;z-index:99999;width:min(460px,calc(100vw - 32px));
    max-height:75vh;display:none;flex-direction:column;background:#fff;color:#1d1d1f;border:1px solid #bbb;
    border-radius:10px;box-shadow:0 8px 30px rgba(0,0,0,.25);font:14px/1.45 system-ui}
  #rv-panel.open{display:flex}
  #rv-head{display:flex;align-items:center;gap:8px;padding:10px 12px;border-bottom:1px solid #ddd}
  #rv-head b{flex:1}
  .rv-pill{padding:2px 9px;border-radius:10px;font-size:12px;font-weight:600;color:#fff}
  .rv-pill.tog{cursor:pointer} .rv-pill.tog:hover{outline:2px solid #0003}
  .rv-working{background:#b26b00}.rv-queued{background:#7b1fa2}.rv-unread{background:#0b63ce}.rv-read{background:#2e7d32}
  .rv-closed{background:#666}.rv-none{background:#999}.rv-asking{background:#c62828}
  #rv-thread{overflow:auto;padding:10px 12px;flex:1;overflow-anchor:none}
  .rv-seam{justify-content:center;text-align:center;margin:0 0 10px}
  .rv-seam.rv-meta{border-bottom:1px dashed #ccc;padding-bottom:3px}
  .rv-msg{margin:0 0 10px;padding:8px 10px;border-radius:8px;white-space:pre-wrap;word-wrap:break-word}
  .rv-user{background:#eef4ff}.rv-claude{background:#f3f3f3}.rv-system{background:#fff6e0;font-size:13px}
  .rv-meta{font-size:11px;color:#777;margin-bottom:3px}
  .rv-ask{background:#fdecea;border:1px solid #e8b4ae;font-size:13px;white-space:normal}
  .rv-ask summary{cursor:pointer;word-break:break-all}
  .rv-ask pre{white-space:pre-wrap;word-break:break-all;margin:4px 0;font-size:12px;background:#fff;padding:4px;border:1px solid #eee;max-height:25vh;overflow:auto}
  .rv-ask .rv-row button.deny{border-color:#c62828;color:#c62828}
  .rv-said{font-size:12px;color:#555;margin-top:4px}
  .rv-inbox{background:#f5f8fe;border:1px dashed #0b63ce}.rv-inbox .rv-row{margin-top:4px}.rv-inbox button{font-size:12px;padding:2px 8px}
  #rv-denials{padding:8px 12px;border-top:1px solid #ddd;background:#fff8f0;display:none;flex-shrink:0}
  #rv-login{padding:8px 12px;border-top:1px solid #ddd;background:#fdecea;display:none;flex-shrink:0;font:13px system-ui}
  #rv-login button{padding:5px 10px;border-radius:6px;border:1px solid #999;background:#fafafa;cursor:pointer;font:13px system-ui}
  #rv-login button.primary{background:#0b63ce;border-color:#0b63ce;color:#fff}
  #rv-login input{flex:1;min-width:0;padding:5px 8px;border:1px solid #999;border-radius:6px;font:13px ui-monospace,monospace}
  #rv-login .rv-meta{margin-top:4px}
  #rv-dlist{max-height:22vh;overflow:auto;margin:6px 0;padding-left:18px}
  #rv-dlist li{margin:3px 0;font-size:12.5px;word-break:break-all}
  #rv-dlist summary{cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  #rv-dlist details[open] summary{white-space:normal}
  #rv-dlist pre{white-space:pre-wrap;margin:4px 0;font-size:12px;background:#fff;padding:4px;border:1px solid #eee}
  #rv-thread{min-height:80px}
  #rv-foot{flex-shrink:0}
  #rv-foot{padding:10px 12px;border-top:1px solid #ddd}
  #rv-text{width:100%;box-sizing:border-box;min-height:70px;font:14px system-ui;padding:6px}
  .rv-row{display:flex;gap:6px;margin-top:6px;flex-wrap:wrap}
  .rv-row button,#rv-denials button{padding:5px 10px;border-radius:6px;border:1px solid #999;background:#fafafa;cursor:pointer;font:13px system-ui}
  @media (hover:hover) and (pointer:fine){#rv-save{display:none}}   /* Enter sends; touch screens keep the button */
  .rv-row button.primary{background:#0b63ce;color:#fff;border-color:#0b63ce}
  button:disabled{opacity:.5;cursor:default}
  #rv-ctx{font-size:12px;color:#777;white-space:nowrap;cursor:pointer}
  #rv-costbox{display:none;margin:0 0 6px;padding:6px 8px;border-radius:6px;background:#f4f4f2;font-size:12px}
  #rv-costbox.open{display:block} .rv-cbline{font-family:monospace;white-space:pre-wrap;overflow-wrap:anywhere}
  .rv-hist{display:flex;align-items:flex-end;gap:3px;margin-top:6px;height:72px;overflow-x:auto}
  .rv-hbin{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%;min-width:34px;padding:0;border:0;background:none;font-size:10px;color:#555;cursor:pointer}
  .rv-hbin i{display:block;width:22px;background:#2a78d6;border-radius:3px 3px 0 0} .rv-hbin:disabled{cursor:default}
  .rv-msg.rv-flash{outline:2px solid #2a78d6;outline-offset:2px}
  #rv-sedit{display:none;margin-top:6px;padding:8px;border-radius:6px;background:#f3f3f3;font-size:12.5px}
  #rv-mbox{display:none;margin-top:6px;padding:8px;border-radius:6px;background:#f3f3f3;font-size:12.5px}
  #rv-mbox.open{display:block} #rv-mto{width:100%;box-sizing:border-box;font:13px ui-monospace,monospace;padding:3px 5px}
  #rv-mcheck{margin:4px 0} #rv-mcheck.bad{color:#b3261e} #rv-mcheck.ok{color:#1b7f3b}
  .rv-srow{display:flex;align-items:center;gap:6px;margin-bottom:6px;flex-wrap:wrap}
  .rv-srow>b{font-weight:normal;width:58px}
  #rv-skind button{padding:3px 10px;border-radius:12px;border:1px solid #0b63ce;background:#fff;color:#0b63ce;cursor:pointer;font:12.5px system-ui}
  #rv-sdays button{width:34px;padding:3px 0;border-radius:5px;border:1px solid #999;background:#fff;color:#1d1d1f;cursor:pointer;font:12.5px system-ui}
  #rv-skind button.on,#rv-sdays button.on{background:#0b63ce;color:#fff;border-color:#0b63ce}
  #rv-sedit input[type=date],#rv-sedit input[type=time]{font:13px system-ui;padding:2px 4px;border:1px solid #999;border-radius:4px}
  #rv-snext{color:#2e7d32;margin-bottom:6px} #rv-snext.err{color:#c62828}
  #rv-stext{width:100%;box-sizing:border-box;min-height:56px;font:13px system-ui;padding:5px;margin-bottom:6px}
  #rv-sedit label{display:block;cursor:pointer}
  #rv-slist{margin-top:6px;font-size:12.5px}
  .rv-shead{font-weight:600;color:#555}
  .rv-sitem{display:flex;gap:6px;align-items:baseline;margin-top:3px}
  .rv-sitem b{white-space:nowrap} .rv-sitem i{color:#777;font-style:normal;white-space:nowrap}
  .rv-sitem span{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#555}
  .rv-sitem.paused{opacity:.55}
  .rv-sitem button{border:0;background:none;cursor:pointer;padding:0 2px;color:#0b63ce;font:12px system-ui}
  .rv-sitem button[data-op=delete]{color:#555;font-size:14px;line-height:1}
  #rv-colls{margin-top:6px;font-size:12.5px}
  #rv-colls summary{cursor:pointer;color:#555}
  #rv-colllist{display:flex;flex-wrap:wrap;gap:4px;margin:4px 0;max-height:92px;overflow-y:auto}
  .rv-coll{display:inline-flex;align-items:center;gap:2px;padding:1px 4px 1px 8px;border-radius:10px;background:#eef4ff;max-width:100%}
  .rv-coll a{color:#0b63ce;text-decoration:none;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .rv-coll.gone a{color:#999;text-decoration:line-through}
  .rv-coll button{border:0;background:none;cursor:pointer;font-size:14px;line-height:1;padding:0 2px;color:#555}
  .rv-coll button.rv-cname{font:12.5px system-ui;color:#1b7a3a;padding:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .rv-coll.read{background:#e6f4ea} .rv-coll.own{background:#fde4e1} .rv-coll.own button.rv-cname{color:#b3261e}
  .rv-coll.all{background:#a50e0e} .rv-coll.all button,.rv-coll.all a{color:#fff}
  .rv-coll.gone button.rv-cname{color:#999;text-decoration:line-through}
  #rv-collres{max-height:120px;overflow-y:auto;overscroll-behavior:contain}
  .rv-hit{display:flex;align-items:center;gap:6px;height:30px;box-sizing:border-box;border-bottom:1px solid #eee}
  .rv-hit .rv-hitx{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .rv-hit i{color:#777}
  .rv-hit button{flex:none;white-space:nowrap}
  #rv-colllink{flex:1;min-width:0;font:13px system-ui;padding:4px 6px;border:1px solid #999;border-radius:6px}
  #rv-model,#rv-autocompact{font:12px system-ui;padding:1px 2px;border:1px solid #bbb;border-radius:6px;background:#fff;color:#1d1d1f;text-overflow:ellipsis}
  #rv-model{width:6rem} #rv-autocompact{width:9rem}   /* fixed, so a long model name does not move the header; the opened list fits its text */
  #rv-close.on{background:#dcfce7;border-color:#2e7d32;color:#2e7d32}
  #rv-ctx.warn{color:#b26b00;font-weight:600} #rv-ctx.high{color:#c62828;font-weight:600}
  #rv-stale{display:none;margin:0 0 6px;padding:6px 8px;border-radius:6px;background:#ffe0e0;font-size:12.5px}
  #rv-cardnote{display:none;margin:0 0 6px;padding:6px 8px;border-radius:6px;background:#ffe0e0;font-size:12.5px}
  #rv-ctxnote{display:none;margin:0 0 6px;padding:6px 8px;border-radius:6px;background:#fff6e0;font-size:12.5px}
  #rv-ctxnote summary{cursor:pointer;font-weight:600} #rv-ctxnote[open] summary{margin-bottom:4px}
  #rv-chip{display:none;align-items:flex-start;gap:6px;margin:0 0 6px;padding:5px 8px;border-radius:6px;background:#eef4ff;font-size:12.5px}
  #rv-chip details,.rv-sel{flex:1;min-width:0}
  #rv-chip summary,.rv-sel summary{cursor:pointer;color:#0b63ce;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  #rv-chip details[open] summary,.rv-sel[open] summary{white-space:normal}
  #rv-files{display:none;flex-wrap:wrap;gap:4px;margin:0 0 6px}
  .rv-file{display:inline-flex;align-items:center;gap:4px;max-width:100%;padding:2px 4px 2px 8px;border-radius:10px;background:#eef4ff;font-size:12.5px}
  .rv-file span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap} .rv-file i{color:#777;font-style:normal;white-space:nowrap}
  .rv-file.up{opacity:.6}
  .rv-file button{border:0;background:none;cursor:pointer;font-size:14px;line-height:1;padding:0 2px;color:#555}
  #rv-panel.rv-dragging{outline:3px dashed #0b63ce;outline-offset:-3px}
  #rv-panel.rv-dragging #rv-foot::before{content:"Drop to attach";display:block;margin:0 0 6px;padding:6px 8px;border-radius:6px;background:#eef4ff;color:#0b63ce;font-weight:600;text-align:center}
  #rv-unsel{border:0;background:none;cursor:pointer;font-size:15px;line-height:1;padding:0 2px;color:#555}
  .rv-quote{margin:4px 0 2px;padding:4px 8px;border-left:3px solid #9bb8e8;background:#fff;color:#333;
    white-space:pre-wrap;max-height:30vh;overflow:auto;font-size:12.5px}
  .rv-sel{margin:0 0 6px;font-size:12.5px}
  #rv-ask{position:absolute;z-index:99999;display:none;padding:3px 9px;border-radius:12px;border:1px solid #0b63ce;
    background:#0b63ce;color:#fff;font:600 12px system-ui;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.2)}
  .rv-changed{background:rgba(255,213,0,.28)!important;box-shadow:0 0 0 3px rgba(255,213,0,.28)}
  body.rv-nohl .rv-changed{background:none!important;box-shadow:none}
  .rv-removed{margin:4px 0;padding:2px 8px;border-left:3px solid #d93025;background:rgba(217,48,37,.14)}
  .rv-removed>summary{cursor:pointer;color:#c5221f;font:600 12px system-ui}
  #rv-perms{margin-top:6px;font-size:.9em}
  #rv-perms summary{cursor:pointer;opacity:.75}
  #rv-perms ul{margin:4px 0;padding-left:20px}
  #rv-perms li{word-break:break-all}
  #rv-perms i{opacity:.75}
  #rv-perms li.unusable code{opacity:.5}
  #rv-perms button{border:0;background:none;cursor:pointer;font-size:14px;line-height:1;padding:0 4px;color:#555}
  .rv-ins{background:rgba(255,213,0,.6);border-radius:2px;box-shadow:0 0 0 1px rgba(255,213,0,.6)}
  .rv-del{color:#c5221f;background:rgba(217,48,37,.12);text-decoration:line-through;margin:0 .15em;user-select:none}
  body.rv-nohl .rv-ins{background:none;box-shadow:none} body.rv-nohl .rv-del{display:none}
  body.rv-nohl .rv-removed{display:none}
  .rv-undo{position:absolute;z-index:99990;padding:1px 9px;border:1px solid #b08900;border-radius:11px;background:#ffe57a;
    color:#4d3b00;font:600 12.5px/18px system-ui;cursor:pointer;box-shadow:0 1px 4px rgba(0,0,0,.3)}
  .rv-undo:hover{filter:brightness(1.06)} .rv-undo:disabled{cursor:default;opacity:.45}
  .rv-redo{border-color:#0b63ce;background:#0b63ce;color:#fff}
  .rv-undone{outline:2px dashed #0b63ce;outline-offset:3px}
  body.rv-nohl .rv-undo{display:none} body.rv-nohl .rv-undone{outline:none}
  .rv-clip{max-height:11.6em;overflow:hidden;-webkit-mask-image:linear-gradient(#000 70%,transparent);mask-image:linear-gradient(#000 70%,transparent)}
  .rv-more{display:block;margin-top:4px;padding:0;border:0;background:none;color:#0b63ce;cursor:pointer;font:600 12px system-ui}
  .rv-jump{color:#0b63ce;cursor:pointer;text-decoration:underline}
  .rv-jump.rv-broken{color:inherit;cursor:help;text-decoration:underline dotted} .rv-nres.rv-broken{opacity:.45;text-decoration:line-through;cursor:help}
  @keyframes rv-flash{0%,40%{outline-color:#0b63ce}100%{outline-color:transparent}}
  .rv-flash{outline:3px solid transparent;outline-offset:3px;animation:rv-flash 1.8s ease-out}
  #rv-toast{position:fixed;right:110px;bottom:16px;z-index:99999;display:none;align-items:center;gap:8px;padding:6px 10px;
    border-radius:8px;background:#1d1d1f;color:#fff;font:13px system-ui;box-shadow:0 4px 14px rgba(0,0,0,.3)}
  #rv-toast button{border:0;background:none;color:#8ab4f8;cursor:pointer;font:600 13px system-ui;padding:0 2px}
  #rv-toast button.x{color:#bbb;font-size:16px;line-height:1}
  #rv-addnote{position:absolute;z-index:99999;display:none;padding:3px 9px;border-radius:12px;border:1px solid #e0b400;
    background:#fff3b0;color:#4d3b00;font:600 12px system-ui;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.2)}
  mark.rv-note{background:rgba(255,213,0,.42);color:inherit;border-bottom:2px solid #e0b400;border-radius:2px;cursor:pointer;padding:0}
  mark.rv-note.sent{background:rgba(11,99,206,.13);border-bottom-color:#0b63ce}
  mark.rv-note.done{background:rgba(0,0,0,.06);border-bottom-color:#bbb}
  mark.rv-note.rv-nend::after{content:attr(data-n);display:inline-block;margin-left:2px;min-width:14px;height:14px;padding:0 3px;box-sizing:border-box;
    border-radius:7px;background:#e0b400;color:#fff;font:700 10px/14px system-ui;text-align:center;vertical-align:super}
  mark.rv-note.sent.rv-nend::after{background:#0b63ce} mark.rv-note.done.rv-nend::after{background:#999;content:"✓" attr(data-n)}
  #rv-notepop{position:absolute;z-index:99999;display:none;max-width:320px;padding:6px 9px;border:1px solid #e0b400;border-radius:6px;
    background:#fff9d6;color:#1d1d1f;font:13px/1.4 system-ui;box-shadow:0 4px 14px rgba(0,0,0,.2);white-space:pre-wrap;word-wrap:break-word}
  #rv-notepop .rv-meta{white-space:normal} #rv-notepop .rv-nans{margin-top:4px;padding-top:4px;border-top:1px dashed #e0b400;color:#555}
  #rv-notepop .rv-row button{font-size:12px;padding:2px 8px}
  #rv-notepop{max-height:60vh;overflow:auto} #rv-notepop .rv-nans.owner{color:#0b63ce}
  .rv-svgnote{paint-order:stroke;stroke:rgba(255,213,0,.75);stroke-width:5px;stroke-linejoin:round;cursor:pointer}
  .rv-svgnote.sent{stroke:rgba(11,99,206,.25)} .rv-svgnote.done{stroke:rgba(0,0,0,.12)} .rv-svgnote.noanswer{stroke:rgba(198,40,40,.3)}
  .rv-svgpin{cursor:pointer;user-select:none} .rv-svgpin rect{fill:#e0b400} .rv-svgpin text{fill:#fff;stroke:none;font:bold 10px system-ui}
  .rv-svgpin.sent rect{fill:#0b63ce} .rv-svgpin.done rect{fill:#999} .rv-svgpin.noanswer rect{fill:#c62828}
  mark.rv-note.rv-moved{background:none;border-bottom:none} mark.rv-note.rv-moved::after{outline:1px dashed #555;outline-offset:1px}
  mark.rv-note.noanswer{border-bottom-color:#c62828} mark.rv-note.noanswer.rv-nend::after{background:#c62828}
  .rv-npoint{margin-bottom:4px} .rv-nres{display:inline-block;margin:0 2px;padding:0 5px;border-radius:8px;cursor:pointer;
    font:600 12px system-ui;text-decoration:none;background:#fff3b0;color:#7a6200;border:1px solid #e0b400}
  .rv-nres.done{background:#eee;color:#1a7f37;border-color:#bbb} .rv-nres.noanswer{background:#fdecea;color:#c62828;border-color:#c62828}
  #rv-notepop textarea{display:block;box-sizing:border-box;width:300px;max-width:100%;min-height:5em;margin:4px 0;padding:4px 6px;
    font:13px/1.4 system-ui,sans-serif;border:1px solid #e0b400;border-radius:4px;resize:vertical}
  #rv-notes{margin-top:6px;font-size:12.5px} #rv-notes summary{cursor:pointer;color:#555}
  #rv-requests{margin:8px 0;padding:4px 8px;border:1px solid #e0b400;border-radius:6px;background:#fffbe6;font:13px system-ui}
  #rv-requests button{font-size:12px;margin-left:4px}
  .rv-rchip{display:inline-block;margin:2px 4px;padding:1px 8px;border-radius:10px;background:#fff3b0;border:1px solid #e0b400;cursor:pointer}
  .rv-rchip.draft{background:#fdecea;border-color:#c62828;color:#c62828;font-weight:600} .rv-rchip.sent{background:#e8f0fe;border-color:#0b63ce}
  .rv-rchip.done,.rv-rchip.rejected,.rv-rchip.withdrawn{opacity:.7}
  .rv-rentry{margin-top:6px;padding-top:4px;border-top:1px solid #e0b400} .rv-rentry.done,.rv-rentry.rejected,.rv-rentry.withdrawn{opacity:.75}
  .rv-rlink{cursor:pointer;color:#c62828;font-weight:600}
  #rv-mgr{margin:0 4px;padding:1px 8px;border:1px solid #aaa;border-radius:11px;background:#fff;color:#666;font:12px system-ui;cursor:pointer}
  #rv-mgr.on{background:#fbf0d9;border-color:#a86b00;color:#a86b00;font-weight:600}
  .rv-coll.card{background:#eef4ff} .rv-coll.card button.rv-cname{color:#2563a8} .rv-tteam{font-size:10.5px;color:#a86b00;margin-left:3px}
  #rv-requests.mgr{border-color:#a86b00;background:#fffdf7} #rv-requests #rv-mgr{margin:0 6px 0 6px}
  #rv-team{margin:4px 0 0;padding-top:4px;border-top:1px dashed #a86b00}
  #rv-team .rv-tscroll{overflow-x:auto} #rv-team svg{display:block;margin:0 auto} #rv-team .rv-tn,#rv-team .rv-te{cursor:pointer}
  #rv-team .rv-tn:hover rect.box{stroke-width:2.6} #rv-team .rv-te:hover rect{stroke-width:2}
  #rv-teampop{position:absolute;z-index:99999;display:none;max-width:360px;max-height:60vh;overflow:auto;padding:6px 9px;border:1px solid #a86b00;
    border-radius:6px;background:#fffdf7;color:#1d1d1f;font:13px/1.4 system-ui;box-shadow:0 4px 14px rgba(0,0,0,.2);word-wrap:break-word}
  #rv-teampop .rv-row button{font-size:12px;padding:2px 8px} #rv-teampop pre{white-space:pre-wrap;margin:3px 0;font-size:12px;background:#fff;padding:3px;border:1px solid #eee}
  #rv-teampop .rv-tsec{margin-top:6px;padding-top:4px;border-top:1px dashed #a86b00}
  .rv-nitem{display:flex;gap:6px;align-items:baseline;margin-top:3px;line-height:20px}
  #rv-notelist{max-height:92px;overflow-y:auto;overscroll-behavior:contain}   /* 4 rows, then it scrolls */
  .rv-nitem b{min-width:16px;text-align:center;border-radius:8px;background:#e0b400;color:#fff;font-size:11px}
  .rv-nitem.sent b{background:#0b63ce} .rv-nitem.done{opacity:.55} .rv-nitem.done b{background:#999}
  .rv-nitem span{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;cursor:pointer}
  .rv-nitem i{color:#777;font-style:normal;white-space:nowrap}
  .rv-nitem button{border:0;background:none;cursor:pointer;padding:0 2px;color:#0b63ce;font:12px system-ui}
  .rv-nitem button[data-nop=delete]{color:#555;font-size:14px;line-height:1}
  #rv-notechips{display:none;flex-wrap:wrap;gap:4px;margin:0 0 6px}
  .rv-nchip{display:inline-flex;align-items:center;gap:4px;max-width:100%;padding:2px 4px 2px 8px;border-radius:10px;background:#fff3b0;font-size:12.5px}
  .rv-nchip span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .rv-nchip button{border:0;background:none;cursor:pointer;font-size:14px;line-height:1;padding:0 2px;color:#555}`;
  document.head.insertAdjacentHTML("beforeend", "<style>" + css + "</style>");
  document.body.insertAdjacentHTML("beforeend", `
  <button id="rv-btn">Chat</button><button id="rv-ask">Ask the agent about this</button><button id="rv-addnote" title="Leave a note on this text; send your notes together later (Chat: Sticky notes)">+ Sticky note</button><div id="rv-notepop"></div>
  <div id="rv-toast"><span id="rv-toastmsg"></span><button id="rv-toastgo"></button><button id="rv-toastx" class="x" title="Close">&times;</button></div>
  <div id="rv-panel">
    <div id="rv-head"><b>Chat</b><span id="rv-ctx" title="tokens in this session's context, resent with every message; click: cost per answer"></span><select id="rv-model" title="Model for this agent's next messages (Sonnet uses fewer of your Claude limits than Opus; the local gpt-oss and GenAI Studio models use none, but are weaker)"></select><select id="rv-autocompact" title="Auto compact: when a run ends with the context at this size or more, the agent compacts the conversation by itself"></select><span id="rv-status" class="rv-pill rv-none">none</span>
      <button id="rv-x" style="border:0;background:none;font-size:18px;cursor:pointer">&times;</button></div>
    <div id="rv-costbox"></div>
    <div id="rv-thread"></div>
    <div id="rv-denials"><b>Claude was blocked from:</b><ul id="rv-dlist"></ul>
      <div class="rv-row"><button id="rv-once" title="For the retry this starts only">Allow once</button><button id="rv-always" title="For every later run of this agent, and of the agents that list it as a colleague">Always allow</button><button id="rv-dismiss" title="Clear this list without granting anything (the agent list stops saying needs you)">Dismiss</button></div></div>
    <div id="rv-login"><b id="rv-lhead"></b><div id="rv-lbody"></div></div>
    <div id="rv-foot"><div id="rv-stale">DirAI was updated. Send or clear your message and this tab reloads, or reload it now.</div><details id="rv-ctxnote"><summary id="rv-ctxsum"></summary><span id="rv-ctxbody"></span></details><div id="rv-cardnote"></div><div id="rv-chip"></div><div id="rv-notechips"></div><div id="rv-files"></div><textarea id="rv-text" placeholder="Message this agent... (Enter to send, Shift+Enter for a new line, paste or drop files to attach)"></textarea>
      <div class="rv-row"><button id="rv-save" class="primary">Send</button><button id="rv-attach" title="Attach files (or drop them on the page, or paste an image into the box)">📎</button><input type="file" id="rv-pick" multiple hidden>
        <button id="rv-sched" title="Send a message to this agent at a time you pick, once or repeating (it waits if the agent is busy then)">Schedule…</button>
        <button id="rv-new" title="Your next message starts a fresh session (the agent re-reads its index.html and the last few messages)">New chat</button><button id="rv-close">TaskDone</button><button id="rv-cancel" style="display:none" title="Stop this run (or take the message out of the queue). The session is kept: change the model if you like, then send another message to continue.">Cancel</button><button id="rv-hl" style="display:none" title="Parts of index.html the agent added or changed in its latest run that edited it">Hide changes</button><button id="rv-move" title="Move or rename this agent's folder: its chat, session, the agents inside it and the links to it come along">Move…</button></div>
      <div id="rv-mbox"><b>Move this agent to</b> (a folder in the tree; Tab or pick to complete)
        <input id="rv-mto" list="rv-mdirs" spellcheck="false" autocomplete="off"><datalist id="rv-mdirs"></datalist>
        <div id="rv-mcheck"></div>
        <div class="rv-row"><button id="rv-mgo" class="primary" disabled>Move…</button><button id="rv-mcancel">Cancel</button></div></div>
      <div id="rv-sedit">
        <div class="rv-srow"><b>Send</b><span id="rv-skind"><button data-kind="once">Once</button> <button data-kind="daily">Daily</button> <button data-kind="weekly">Weekly</button> <button data-kind="hourly">Every hour</button></span></div>
        <div class="rv-srow" id="rv-sdaterow"><b>on</b><input type="date" id="rv-sdate"></div>
        <div class="rv-srow" id="rv-sdaysrow"><b>on</b><span id="rv-sdays">${["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"].map((d, i) => `<button data-day="${i}">${d}</button>`).join(" ")}</span></div>
        <div class="rv-srow"><b>at</b><input type="time" id="rv-stime"><span id="rv-stz" class="rv-meta"></span></div>
        <div id="rv-snext"></div>
        <textarea id="rv-stext" placeholder="The message to send"></textarea>
        <div class="rv-srow"><b>Each run</b><span><label><input type="radio" name="rv-ssess" value="fresh"> fresh chat (re-reads index.html)</label><label><input type="radio" name="rv-ssess" value="continue"> continue this chat</label></span></div>
        <div class="rv-row"><button id="rv-ssave" class="primary">Save schedule</button><button id="rv-scancel">Cancel</button></div></div>
      <div id="rv-slist"></div>
      <details id="rv-notes"><summary id="rv-notessum" title="Notes you left on text of this page (select text, then + Sticky note). Send puts the open ones in your next message">Sticky notes</summary>
        <div id="rv-notelist"></div>
        <div class="rv-row"><button id="rv-notesend" class="primary" title="Put the open notes in the message box (× on one leaves it out), then send">Send notes</button><button id="rv-noteclear" title="Delete the done notes and the agent's answers on them (they stay until you do)">Clear done</button></div></details>
      <details id="rv-colls"><summary id="rv-collsum" title="Other agents this one may read (read-only) and whose granted permissions it shares; their summary cards go in its instructions">Colleagues</summary>
        <div id="rv-colllist"></div>
        <div class="rv-row"><input id="rv-colllink" placeholder="Paste a link to another agent's page, or type a keyword"><button id="rv-colladd">Add</button></div>
        <div id="rv-collres"></div></details></div>
  </div>`);

  const $ = id => document.getElementById(id);
  let state = null, timer = null;
  let files = [];   // dropped on the panel for the next message: {name, size, path (once saved in pasted/)}
  let notePins = [];   // ids of the sticky notes that go with the next message (Send notes; × on a chip drops one)
  // redraw the thread only when it changed, and keep the reader's scroll position;
  // jump to the newest message only on first load and after the owner sends something;
  // a reply that arrives while the reader is at the bottom shows from its first line
  let shownThread = null, scrollToEnd = true, keepTop = null;
  const atEnd = box => box.scrollHeight - box.scrollTop - box.clientHeight < 40;
  const LABEL = {closed: "TaskDone"};   // shown name for a stored status
  const esc = s => s.replace(/[&<>]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;"}[c]));
  const attr = s => esc(s).replace(/"/g, "&quot;");   // for a value in an attribute
  // another agent's name (its folder, relative to the tree) as a link to its page, in a new tab
  // short: show only its last folder name (the full path stays in the tooltip)
  const agentLink = (rel, short) => `<a class="rv-alink" href="${attr("/" + rel.split("/").map(encodeURIComponent).join("/") + "/index.html")}" ` +
    `target="_blank" rel="noopener" title="Open ${attr(rel)}'s page in a new tab">${esc(short ? rel.split("/").pop() : rel)}</a>`;

  // An open panel stays open across a reload, at the same place in the thread
  function keepOpen() {
    try {
      if (!$("rv-panel").classList.contains("open")) return;
      sessionStorage.setItem("rv-open", "1");
      if (!atEnd($("rv-thread"))) sessionStorage.setItem("rv-top", $("rv-thread").scrollTop);
    } catch (e) {}
  }
  // The scripts changed on the server since this tab loaded (st.ui): reload, unless that would
  // throw away a message being typed; then just say so. An open panel stays open.
  // the Share popover (share.js) is open: a reload would close it mid-way (an invite half typed, proposal 79)
  const shareOpen = () => { const p = document.getElementById("rv-share-pop"); return !!p && p.classList.contains("open"); };
  function stale() {
    if (!$("rv-text").value.trim() && !schedEditing() && !files.length && !notePins.length && !shareOpen()) {
      keepOpen();
      return location.reload();
    }
    $("rv-stale").style.display = "block";
    clearTimeout(timer);
    timer = setTimeout(refresh, 4000);
  }
  function render(st) {
    if (render.ui === undefined) render.ui = st.ui;
    else if (st.ui !== render.ui) return stale();
    state = st;
    const s = st.status;
    const asking = !!st.asking;   // a run waits for the owner's answer in the thread
    const needs = asking || st.denials.length > 0;   // or refused actions wait for a decision (#rv-denials), as in the agent list
    // a manager's pill follows the agents its sent requests wait on (agents._waits_on): one needs you, or one works
    const via = st.via || {}, viaAsk = !needs && (via.asking || []).length > 0;
    const viaWork = !needs && !viaAsk && (via.working || []).length > 0 && s !== "working" && s !== "queued";
    const shown = needs || viaAsk ? "asking" : viaWork ? "working" : s;
    $("rv-status").textContent = (needs || viaAsk ? "needs you" : LABEL[shown] || shown) +
      (viaAsk ? ": " + via.asking.map(p => p.split("/").pop()).join(", ") : viaWork ? ": " + via.working.map(p => p.split("/").pop()).join(", ") +
       (s === "unread" ? " · new reply" : "") : "");
    $("rv-status").className = "rv-pill rv-" + shown;
    $("rv-status").dataset.via = viaAsk ? "Its requests wait on these agents, and they need you" :
      viaWork ? "Its requests wait on these agents, working on them" : "";   // the title, set with the read/unread switch
    $("rv-close").textContent = s === "closed" ? "TaskDone ✓" : "TaskDone";   // pressed once closed; a click then makes it read
    $("rv-close").classList.toggle("on", s === "closed");
    $("rv-btn").textContent = "Chat" + (needs ? " ❗" : s === "unread" ? " •" : s === "working" || s === "queued" ? " …" : "");
    diraiTabAlert(shown === "asking" ? "needs" : shown);   // the tab's icon: a dot in the pill's colour (tab_alert.js)
    if (asking && !render.asking) scrollToEnd = true;   // bring a new prompt into view
    // a run ended (a new reply, also before any SLURM jobs it left are done): files.js reloads the folder
    const last = (st.thread.filter(m => m.role === "claude").pop() || {}).time || "";
    const newReply = render.lastReply !== undefined && last !== render.lastReply;
    if (newReply) document.dispatchEvent(new Event("dirai:run-done"));
    render.lastReply = last;
    render.asking = asking;
    // waiting on SLURM jobs still counts as working, but a new comment can go in
    const watching = (st.watching || []).length > 0;
    const busy = (s === "working" || s === "queued") && !watching;
    const inbox = st.inbox || [];   // messages sent while it was busy (agents.py INBOX_MAX)
    if (inbox.length) $("rv-status").textContent += " · " + inbox.length + " queued";
    const threadKey = JSON.stringify([st.thread, inbox, busy]);
    if (threadKey !== shownThread) {
      const box = $("rv-thread"), top = box.scrollTop, wasAtEnd = atEnd(box);
      const opened = [...box.querySelectorAll(".rv-sel")].map(d => d.open);   // keep expanded quotes expanded
      const costs = answerCosts(st.thread).each;
      box.innerHTML = `<div id="rv-older">${olderHtml()}</div>` + (st.thread.map((m, i) => m.role === "ask" ? askHtml(m) :
        `<div class="rv-msg rv-${m.role}" data-i="${i}"><div class="rv-meta">${m.from ? "from " + m.from.split(", ").map(f => agentLink(f, true)).join(", ") + ", sent by you" : m.role}${m.scheduled ? " (scheduled" + (/^(hour|day|week)$/.test(m.scheduled) ? ", every " : ": ") + m.scheduled + ")" : ""}${m.later ? " (sent later, held for " + m.later + ")" : ""}${m.model ? " (" + m.model + ")" : ""} · ${m.time}${answerTokens(m) != null ? ` · <span title="${tokTitle(m.tokens)}">${kTok(answerTokens(m))} tokens</span>` : m.cost != null ? ` · <span title="session total $${m.cost}">$${money(costs[i])}</span>` : ""}</div>${m.selection ? selHtml(m.selection) : ""}${m.notes ? notesHtml(m.notes) : ""}${m.notes_result ? notesResultHtml(m.notes_result) : ""}${m.requests ? requestLinksHtml(m.requests) : ""}${m.role === "claude" ? replyHtml(m) : m.from && m.text ? answersHtml(m.text, m.answers) : esc(m.text)}</div>`
      ).join("") || (inbox.length ? "" : '<div class="rv-meta">No comments yet.</div>')) + inboxHtml(inbox, busy);
      box.querySelectorAll(".rv-sel").forEach((d, i) => d.open = !!opened[i]);
      markBroken(box);
      shownThread = threadKey;
      const reply = newReply && wasAtEnd && [...box.querySelectorAll(".rv-claude")].pop();
      if (!$("rv-panel").classList.contains("open")) scrollToEnd = true;        // hidden: scroll when it opens
      else if (keepTop !== null) { box.scrollTop = keepTop; keepTop = null; scrollToEnd = false; }   // back from a reload
      else if (scrollToEnd) { box.scrollTop = box.scrollHeight; scrollToEnd = false; }
      else if (reply) box.scrollTop += reply.getBoundingClientRect().top - box.getBoundingClientRect().top;
      else box.scrollTop = top;
    }
    const sel = $("rv-model");
    if (sel.dataset.models !== st.models.join())
      sel.dataset.models = st.models.join(), sel.innerHTML = st.models.map(m => `<option value="${m}">${(st.model_labels || {})[m] || m[0].toUpperCase() + m.slice(1)}</option>`).join("");
    if (document.activeElement !== sel) sel.value = st.model;
    if (!sel.dataset.base) sel.dataset.base = sel.title;   // the box is fixed-width, so the full name goes in the tooltip
    sel.title = sel.dataset.base + " Now: " + (sel.selectedOptions[0] ? sel.selectedOptions[0].textContent : "");
    sel.disabled = busy;   // takes effect from the next message
    const ac = $("rv-autocompact"), choices = st.auto_compact_choices || [];
    if (ac.dataset.choices !== choices.join())
      ac.dataset.choices = choices.join(), ac.innerHTML = choices.map(n => `<option value="${n}">${n ? "Auto compact " + n / 1000 + "K" : "Auto compact off"}</option>`).join("") + '<option value="now">Compact now</option>';
    if (document.activeElement !== ac) ac.value = st.auto_compact;
    ac.querySelector('option[value="now"]').disabled = busy || !st.session_id;   // as the old Compact button
    // this agent's scheduled messages, soonest first (the server sorts them and writes their times)
    const sch = st.schedules || [], schKey = JSON.stringify(sch);
    if (schKey !== render.shownSched) render.shownSched = schKey, $("rv-slist").innerHTML = sch.length ?
      `<div class="rv-shead">Scheduled for this agent (${sch.length})</div>` + sch.map(s =>
        `<div class="rv-sitem${s.paused ? " paused" : ""}" title="${attr(s.text)}"><b>${esc(s.when)}</b>` +
        `<i>${esc(s.label)}${s.paused ? " · paused" : ""}</i><span>${s.selection ? "📎 " : ""}${esc(s.text.replace(/\s+/g, " "))}</span>` +
        `<button data-op="edit" data-sid="${attr(s.id)}">edit</button>` +
        `<button data-op="${s.paused ? "resume" : "pause"}" data-sid="${attr(s.id)}">${s.paused ? "resume" : "pause"}</button>` +
        `<button data-op="delete" data-sid="${attr(s.id)}" title="Delete">&times;</button></div>`).join("") : "";
    $("rv-text").placeholder = busy ? "The agent is working: your message waits and goes when this run ends (Enter to queue)"
      : "Message this agent... (Enter to send, Shift+Enter for a new line, paste or drop files to attach)";
    $("rv-close").disabled = busy || watching;
    const viaTitle = $("rv-status").dataset.via || "";   // a manager's pill shows an agent it waits on (render)
    const tog = !needs && !viaTitle && (s === "unread" || s === "read") && !busy && !watching;   // the pill itself switches read / unread
    $("rv-status").classList.toggle("tog", tog);
    $("rv-status").title = tog ? "click: mark read / unread" : viaTitle;
    $("rv-new").disabled = busy || !st.session_id;   // nothing to start over from yet
    $("rv-cancel").style.display = busy || watching ? "" : "none";
    document.querySelectorAll(".rv-undo").forEach(b => b.disabled = busy);
    const ctx = st.context, level = ctx == null ? "" : ctx >= st.context_high ? "high" : ctx >= st.context_warn ? "warn" : "";
    const cb = costBoxHtml(st.thread), cbox = $("rv-costbox");
    $("rv-ctx").textContent = ctx == null ? (cb ? "tokens" : "") : "context " + Math.round(ctx / 1000) + "K";
    if (cbox.dataset.key !== cb) cbox.innerHTML = cb, cbox.dataset.key = cb;   // unchanged: a bar's click position stays
    if (!cb) cbox.classList.remove("open");
    $("rv-ctx").className = level;
    $("rv-ctxnote").style.display = level && !busy ? "block" : "none";
    if (level) $("rv-ctxsum").textContent = `Long conversation (${Math.round(ctx / 1000)}K tokens): ` + (st.auto_compact ? `auto compact at ${st.auto_compact / 1000}K, or New chat` : "Compact now (Auto compact menu) or New chat"),
      $("rv-ctxbody").textContent = `This conversation is ${Math.round(ctx / 1000)}K tokens, and every message resends all of it, ` +
      `which uses up your Claude limits faster${level === "high" ? " (a lot faster at this size)" : ""}. ` +
      "Compact summarizes it and keeps the session; New chat starts over from index.html and the last few messages.";
    const card = st.card || [];   // the summary card in index.html (dirai_card.py), checked by the server
    $("rv-cardnote").style.display = card.length && !busy ? "block" : "none";
    $("rv-cardnote").textContent = "Summary card: " + card.join("; ") + ". Ask the agent to fix it.";
    // colleagues: a chip per agent this one may read; a click on its name moves it to the next state
    // (green read → light red ✎ edit its own files → dark red ✎✎ edit everything, asked first → read),
    // ↗ opens its page, ✕ removes it
    const colls = st.colleagues || [], team = new Set(st.team || []);
    $("rv-collsum").textContent = "Colleagues" + (colls.length ? " (" + colls.length + ")" : "");
    const collKey = JSON.stringify([colls, st.team]);
    // the ★ Manager switch (improvement/agent-notes M1) sits in the Requests bar; its Team section under it
    if (String(st.manager || "") !== render.manager) render.manager = String(st.manager || ""), renderRequests();
    teamTick(!!st.manager);
    // a chip shows the folder name, or as many trailing path parts as it takes to tell same-named colleagues apart
    const tail = (p, k) => p.split("/").slice(-k).join("/");
    const chipName = p => {
      if (!p) return "top agent";
      for (let k = 1; ; k++)
        if (k >= p.split("/").length || colls.every(o => o.path === p || tail(o.path, k) !== tail(p, k))) return tail(p, k);
    };
    if (collKey !== render.shownColls) render.shownColls = collKey, $("rv-colllist").innerHTML = colls.map(c => {
      const mode = c.mode || "read", name = chipName(c.path);
      return `<span class="rv-coll ${mode}${c.gone ? " gone" : ""}">` +
        `<button class="rv-cname" data-mode="${attr(c.path)}" data-next="${attr(c.next || "own")}" title="${attr(c.path || "the tree's top agent")}${c.gone ? " (gone)" : ""}: ` +
        `${COLL_SAYS[mode]}${team.has(c.path) ? " (team: linked by requests; × keeps it out)" : ""}. Click: ${COLL_SAYS[c.next || "own"]} (from its next run)">` +
        `${COLL_MARK[mode]}${esc(name)}${team.has(c.path) ? '<i class="rv-tteam">team</i>' : ""}</button>` +
        `<a href="${attr(c.url)}" title="Open its page">↗</a><button data-coll="${attr(c.path)}" title="Remove">&times;</button></span>`;
    }).join("");
    // the agent's own grants, collapsed at the end of its summary card (colleagues' are on their pages);
    // × removes one; the ones no later command can match (lines of inline scripts) come first, greyed.
    // A server started before grant_info existed sends just the rules, without the flags
    const perms = (st.grant_info || (st.grants || []).map(r => ({rule: r}))).slice()
        .sort((a, b) => !!b.unusable - !!a.unusable),
      cardEl = document.getElementById("dirai-card"), permKey = JSON.stringify(perms);
    if (cardEl && permKey !== render.shownPerms) {
      render.shownPerms = permKey;
      let box = $("rv-perms");
      if (!box) {
        box = document.createElement("details"), box.id = "rv-perms", cardEl.appendChild(box);
        box.addEventListener("click", e => {
          const b = e.target.closest("[data-ungrant]");
          if (b) b.disabled = true, post("ungrant", {rules: [b.dataset.ungrant]});
        });
      }
      const junk = perms.filter(p => p.unusable).length;
      box.innerHTML = `<summary title="What this agent was granted beyond the defaults and dirai.json (Always allow, folders named in messages)">` +
        `Permissions (${perms.length}${junk ? ", " + junk + " look unusable" : ""})</summary>` +
        (perms.length ? "<ul>" + perms.map(p => `<li${p.unusable ? ` class="unusable" title="Looks unusable: ${attr(p.unusable)}"` : ""}>` +
          `<code>${esc(p.rule)}</code>${p.denied ? " <i>always denied, has no effect</i>" : ""}` +
          `<button data-ungrant="${attr(p.rule)}" title="Remove (from the next run)">&times;</button></li>`).join("") + "</ul>"
          : "<i>none: only the defaults and dirai.json</i>");
    }
    // S1 (agents.py _denial_info): each entry is checked against the run's own lists, chips included, and says
    // why when a grant can't help or isn't needed; K1: only the never list takes the grant buttons away
    const grantable = st.denials.filter(d => !d.blocked);
    // one line per denial (the same action refused again: one line, ×N); click to see the full command
    const denialKey = JSON.stringify(st.denials);   // same idea: don't collapse opened entries
    if (denialKey !== render.shownDenials) render.shownDenials = denialKey, $("rv-dlist").innerHTML = st.denials.map(d =>
      `<li><details><summary>${d.blocked ? '<i style="color:#a00">always blocked, run it yourself:</i> '
        : d.label ? `<i style="color:#a00">${esc(d.label)}:</i> ` : ""}${esc(d.text.slice(0, 120))}${d.count > 1 ? ` <b>×${d.count}</b>` : ""}</summary>` +
      (d.why ? `<div class="rv-meta">${esc(d.why)}</div>` : "") +
      `<pre>${esc(d.text)}</pre>` + (d.blocked ? "" : `<div class="rv-meta">Allow grants: ${d.rules.map(r => `<code>${esc(r)}</code>` +
        (d.keep && !d.keep.includes(r) ? " <i>(once only: can't recur)</i>" : "")).join(" ")}</div>`) +
      `</details></li>`).join("");
    $("rv-once").style.display = grantable.length ? "" : "none";
    // Always keeps only rules a later command may match: none left (an inline script's lines), no button
    $("rv-always").style.display = grantable.some(d => (d.keep || d.rules).length) ? "" : "none";
    $("rv-denials").style.display = st.denials.length && !busy ? "block" : "none";
    renderLogin(st.login);
    reqInfo = st.request_info || {};
    renderNotes(st.notes || []);
    clearTimeout(timer);
    const signingIn = st.login && st.login.proc && ["starting", "waiting"].includes(st.login.proc.state);
    if (signingIn) timer = setTimeout(refresh, 2000);    // the sign-in link, then the result
    else if (busy || watching) timer = setTimeout(refresh, watching ? 30000 : 4000);
    else timer = setTimeout(refresh, 60000);   // idle: a scheduled or SLURM wake-up run may start
  }
  // Claude runs on this server wait for an expired login (st.login): Log in here (`claude auth login` on
  // the server: open its link, sign in, paste the code the page shows) or Retry after logging in in a terminal.
  // Redrawn only when it changed, so a code being typed isn't wiped.
  function renderLogin(l) {
    const box = $("rv-login"), key = JSON.stringify(l);
    box.style.display = l ? "block" : "none";
    if (!l || key === renderLogin.shown) return;
    renderLogin.shown = key;
    const p = l.proc || {}, host = esc(l.host || "this machine");
    $("rv-lhead").textContent = l.held ? "Claude login expired on " + (l.host || "this machine") : "Logging in to Claude";
    let html = "";
    if (p.state === "starting") html = `<div class="rv-meta">Starting <code>claude auth login</code> on ${host}…</div>` +
      (p.output ? `<pre class="rv-meta">${esc(p.output)}</pre>` : "") + `<div class="rv-row"><button id="rv-lcancel">Cancel</button></div>`;
    else if (p.state === "waiting") html =
      (p.url ? `<div class="rv-row"><button id="rv-lopen" class="primary" data-url="${attr(p.url)}">1. Open the sign-in page</button></div>` : "") +
      `<div class="rv-row"><input id="rv-lcode" placeholder="2. Paste the code the page shows" autocomplete="off"><button id="rv-lsend" class="primary">Send</button><button id="rv-lcancel">Cancel</button></div>` +
      (p.message ? `<div class="rv-meta">${esc(p.message)}</div>` : "");
    else html =
      (p.state === "failed" ? `<div class="rv-meta">${esc(p.message || "Login failed.")}</div>` : "") +
      (p.state === "ok" ? `<div class="rv-meta">Logged in. Sending the waiting messages…</div>` : "") +
      `<div class="rv-row"><button id="rv-lstart" class="primary" title="Runs claude auth login on ${host}; you sign in in a new tab">Log in</button>` +
      `<button id="rv-lretry" title="Already logged in in a terminal (claude, then /login): send the waiting messages now">Retry now</button></div>` +
      `<div class="rv-meta">Or in a terminal on ${host}: <code>claude</code>, then <code>/login</code>. Waiting messages go by themselves within 30 s of a new login.` +
      (l.config_dir ? ` Claude's folder here: <code>${esc(l.config_dir)}</code>.` : "") + `</div>`;
    $("rv-lbody").innerHTML = html;
  }
  $("rv-login").addEventListener("click", e => {
    const id = e.target.id;
    if (id === "rv-lopen") window.open(e.target.dataset.url, "_blank", "noopener");
    else if (id === "rv-lstart") post("claude_login", {op: "start"});
    else if (id === "rv-lretry") post("claude_login", {op: "retry"});
    else if (id === "rv-lcancel") post("claude_login", {op: "cancel"});
    else if (id === "rv-lsend") post("claude_login", {op: "code", code: $("rv-lcode").value.trim()});
  });
  $("rv-login").addEventListener("keydown", e => {
    if (e.target.id === "rv-lcode" && e.key === "Enter") e.preventDefault(), $("rv-lsend").click();
  });
  // a permission prompt from the run (ask mode): Allow / Always allow / Deny while it waits
  const SAID = {allow: "✅ Allowed", always: "✅ Allowed, and always for this agent from now on", deny: "⛔ Denied",
    timeout: "⛔ Denied: no answer within the run's waiting limit", ended: "Not answered: the run ended",
    withdrawn: "Withdrawn by Claude"};
  const COLL_SAYS = {card: "reads its card and files; gets none of its permissions",
    read: "reads its card and files, and gets its granted permissions (not its edits)",
    own: "may edit its own files, not the agents inside it",
    all: "may edit everything in its folder"}, COLL_MARK = {card: "📄 ", read: "", own: "✎ ", all: "✎✎ "};
  function askHtml(m) {
    // once_only: some of it can't recur (a line of an inline script), so Always allow wouldn't keep it
    const always = (m.rules || []).length > 0;
    return `<div class="rv-msg rv-ask"><div class="rv-meta">Claude asks to use · ${m.time}</div>` +
      `<details><summary>${esc(m.text.slice(0, 200))}</summary><pre>${esc(m.detail || m.text)}</pre>` +
      (always ? `<div class="rv-meta">Always allow keeps: ${m.rules.map(r => `<code>${esc(r)}</code>`).join(" ")}</div>` : "") +
      (m.once_only ? `<div class="rv-meta">Not kept by Always (once only): ${esc(m.once_only)}</div>` : "") +
      `</details>` +
      (m.heredoc && !m.answer ? `<div class="rv-meta">An inline script: it asks every time. Deny tells the agent to write it to a file in its folder and run that.</div>` : "") +
      (m.answer ? `<div class="rv-said">${SAID[m.answer] || esc(m.answer)}</div>`
        : `<div class="rv-row" data-ask="${esc(m.id)}"><button data-choice="allow" class="primary">Allow</button>` +
          (always || !m.once_only ? `<button data-choice="always" title="Allow it, and keep the rule for this agent (and the agents that list it as a colleague)">Always allow</button>` : "") +
          `<button data-choice="deny" class="deny">Deny</button></div>`) + `</div>`;
  }
  // Claude reports the session's running total as each answer's cost (agents.py _attempt), so an answer's
  // own cost is its total minus the previous one's in the same session. Entries from before 2026-12 carry
  // no session: there a drop means a new session. start: index of the current session's first entry.
  function answerCosts(thread) {
    let prev = null, start = -1;
    const each = thread.map((m, i) => {
      if (m.cost == null) return null;
      const same = prev && (m.session && prev.session ? m.session === prev.session : m.cost >= prev.cost);
      if (!same) start = i;
      const c = same ? Math.max(0, m.cost - prev.cost) : m.cost;
      prev = m;
      return c;
    });
    return {each, start};
  }
  function money(c) { return c < 0.1 ? c.toFixed(3) : c.toFixed(2); }
  // an answer's tokens: Claude's from its part of the session transcript (agents.py, run_tokens), every
  // request counted (input + cache write + cache read + output); Codex's from its run (cached input is in input)
  function answerTokens(m) {
    const t = m.tokens;
    if (!t) return null;
    return m.engine === "codex" ? (t.input_tokens || 0) + (t.output_tokens || 0) : (t.input_tokens || 0) +
      (t.cache_creation_input_tokens || 0) + (t.cache_read_input_tokens || 0) + (t.output_tokens || 0);
  }
  function kTok(n) { return n < 1000 ? String(n) : n < 1e6 ? (n / 1000).toFixed(n < 1e4 ? 1 : 0) + "K" : (n / 1e6).toFixed(1) + "M"; }
  function tokTitle(t) {
    return [["input", "input_tokens"], ["cached input", "cached_input_tokens"], ["cache write", "cache_creation_input_tokens"],
      ["cache read", "cache_read_input_tokens"], ["output", "output_tokens"]].filter(([, k]) => t[k] != null)
      .map(([l, k]) => l + " " + kTok(t[k])).join(" · ");
  }
  // the box under "context NK": this session's answers in tokens (before 2026-12-04 none carry tokens:
  // their cost instead), and a histogram of tokens per answer; a bar's click jumps to its largest answer,
  // the next click to the next one
  const HIST_EDGES = [1e4, 2e4, 5e4, 1e5, 2e5, 5e5, 1e6, 2e6, 5e6];
  function costBoxHtml(thread) {
    const {each, start} = answerCosts(thread), ans = [], cost = [];
    thread.forEach((m, i) => {
      if (m.role !== "claude" || i < start) return;
      const t = answerTokens(m);
      if (t != null) ans.push([i, t]);
      if (each[i] != null) cost.push(each[i]);
    });
    const s = a => a.length === 1 ? "" : "s";
    if (!ans.length) return cost.length ? `<div class="rv-cbline">per answer      $${money(cost.reduce((x, y) => x + y, 0) / cost.length)} avg · ` +
      `$${money(cost[cost.length - 1])} last (${cost.length} answer${s(cost)} shown, in $: tokens start with the next answer)</div>` : "";
    const avg = ans.reduce((x, a) => x + a[1], 0) / ans.length;
    const bins = HIST_EDGES.concat(Infinity).map(() => []);
    ans.forEach(([i, t]) => bins[HIST_EDGES.concat(Infinity).findIndex(e => t < e)].push([i, t]));
    const used = bins.map((b, j) => b.length ? j : -1).filter(j => j >= 0), most = Math.max(...bins.map(b => b.length));
    const label = j => j === 0 ? "&lt;" + kTok(HIST_EDGES[0]) : kTok(HIST_EDGES[j - 1]) + (j === HIST_EDGES.length ? "+" : "");
    const range = j => j === 0 ? "under " + kTok(HIST_EDGES[0]) : j === HIST_EDGES.length ? kTok(HIST_EDGES[j - 1]) + " or more" :
      kTok(HIST_EDGES[j - 1]) + "–" + kTok(HIST_EDGES[j]);
    let bars = "";
    for (let j = used[0]; j <= used[used.length - 1]; j++) {
      const b = bins[j].sort((x, y) => y[1] - x[1]);
      bars += `<button class="rv-hbin" data-is="${b.map(x => x[0]).join(",")}"${b.length ? "" : " disabled"} title="` +
        `${range(j)} tokens: ${b.length} answer${s(b)}` +
        `${b.length ? "; click: the largest (" + kTok(b[0][1]) + "), again: the next" : ""}">` +
        `<span>${b.length || ""}</span><i style="height:${Math.round(44 * b.length / most)}px"></i><small>${label(j)}</small></button>`;
    }
    return `<div class="rv-cbline">per answer      ${kTok(avg)} avg · ${kTok(ans[ans.length - 1][1])} last (${ans.length} answer${s(ans)} shown)</div>` +
      `<div class="rv-hist">${bars}</div>`;
  }
  // messages waiting for the run to end: edit or remove each until it goes; after a run that ended
  // without a reply (cancelled, failed, server restart) they stay, with Send now
  function inboxHtml(inbox, busy) {
    if (!inbox.length) return "";
    return inbox.map((m, i) => `<div class="rv-msg rv-inbox" data-inbox="${attr(m.id)}"><div class="rv-meta">⏳ queued ${i + 1} of ${inbox.length} · ${m.time}` +
      `${busy ? " · goes when this run ends" : ""}</div>${m.selection ? selHtml(m.selection) : ""}${m.shown_notes ? notesHtml(m.shown_notes) : ""}${esc(m.text)}` +
      `<div class="rv-row"><button data-iop="edit">✎ edit</button><button data-iop="remove">✕ remove</button></div></div>`).join("") +
      (busy ? "" : `<div class="rv-row"><button data-iop="send" class="primary">Send now (${inbox.length === 1 ? "1 message" : "as one message"})</button></div>`);
  }
  // Older chat than agents.json keeps (a month, agents.py THREAD_KEEP_S): pages of 20 turns read from the
  // transcripts (/_review/history, claude_run.history_turns), asked for when you scroll up near the top,
  // the next one as soon as you pass half of the oldest page (or with "Earlier messages"). Kept in this
  // tab only, never saved; the chat's own colours, with "from transcript" in the meta line. A message's
  // selection and sticky notes come folded, as in the chat (claude_run.owner_message).
  const older = {turns: [], more: true, busy: false, before: null, lastTop: 0, lastH: 0};
  const OLD_WHO = {owner: "user", terminal: "user (in a terminal)", scheduled: "user (scheduled)", system: "system"};
  function olderMsg(x) {
    const you = `<div class="rv-msg rv-${x.kind === "system" ? "system" : "user"}"><div class="rv-meta">${OLD_WHO[x.kind] || "user"} · ${esc(x.time)} · from transcript</div>` +
      `${x.selection ? selHtml(x.selection) : ""}${x.notes ? notesHtml(x.notes) : ""}${x.you ? replyHtml({text: x.you, time: "old-u" + x.t}) : ""}</div>`;
    if (x.shown) return you;     // its reply is the oldest one in the chat below
    return you + `<div class="rv-msg rv-claude"><div class="rv-meta">claude${x.reply_time ? " · " + esc(x.reply_time) : ""} · from transcript</div>` +
      `${x.reply ? replyHtml({text: x.reply, time: "old-r" + x.t}) : "(no reply)"}</div>`;
  }
  function olderHtml() {
    const t = older.turns;
    const top = older.more ? `<div class="rv-row rv-seam"><button data-older="1"${older.busy ? " disabled" : ""} title="Older messages, read from Claude's transcripts">${older.busy ? "Loading…" : "Earlier messages"}</button></div>`
      : `<div class="rv-meta rv-seam">Start of history${t.length ? " (first message " + esc(t[0].time) + ")" : ""}</div>`;
    return top + t.map(olderMsg).join("") + (t.length ? `<div class="rv-meta rv-seam">↑ older: from the transcripts · ↓ this chat</div>` : "");
  }
  function paintOlder() {    // redraw the older part only, keeping what you look at in place
    const box = $("rv-thread"), el = $("rv-older");
    if (!el) return 0;
    const h = box.scrollHeight;
    el.innerHTML = olderHtml();
    const d = box.scrollHeight - h;
    box.scrollTop += d;
    older.lastTop = box.scrollTop;
    return d;
  }
  function loadOlder() {
    if (older.busy || !older.more) return;
    older.busy = true;
    paintOlder();
    api("history?agent=" + encodeURIComponent(AGENT) + (older.before != null ? "&before=" + older.before : "")).then(r => {
      older.busy = false;
      if (r && r.turns) {
        older.turns = r.turns.concat(older.turns);
        older.more = r.more;
        older.before = r.before;
      }
      older.lastH = paintOlder();
    }).catch(() => { older.busy = false; paintOlder(); });
  }
  $("rv-thread").addEventListener("scroll", () => {
    const box = $("rv-thread"), up = box.scrollTop < older.lastTop;
    older.lastTop = box.scrollTop;
    if (up && box.scrollTop < Math.max(box.clientHeight, older.lastH / 2)) loadOlder();
  });
  $("rv-thread").addEventListener("click", e => {
    if (e.target.closest("[data-older]")) return loadOlder();
    const ib = e.target.closest("[data-iop]");
    if (ib) {
      const op = ib.dataset.iop, el = ib.closest("[data-inbox]"), id = el && el.dataset.inbox;
      if (op === "send") return post("inbox", {op: "send"});
      if (op === "remove") return post("inbox", {op: "remove", id});
      const m = (state.inbox || []).find(x => x.id === id), text = m && prompt("Edit the queued message:", m.text);
      if (text != null && text.trim()) post("inbox", {op: "edit", id, text});
      return;
    }
    const b = e.target.closest("[data-choice]"), row = b && b.closest("[data-ask]");
    if (!row) return;
    row.querySelectorAll("button").forEach(x => x.disabled = true);
    post("answer", {id: row.dataset.ask, choice: b.dataset.choice});
  });
  const refresh = () => api("state?agent=" + encodeURIComponent(AGENT)).then(render);
  const post = (path, body) => api(path, body).then(r => { if (r.error) alert(r.error); refresh(); });

  // one popover at a time: opening Chat closes the others (the Share popover, share.js), and they close Chat
  const openedChat = () => document.dispatchEvent(new CustomEvent("dirai:popup", {detail: "chat"}));
  document.addEventListener("dirai:popup", e => { if (e.detail !== "chat") $("rv-panel").classList.remove("open"); });
  $("rv-btn").onclick = () => {
    if ($("rv-panel").classList.toggle("open")) openedChat();
    if ($("rv-panel").classList.contains("open") && state && scrollToEnd) {   // no state yet: the first render() does it
      $("rv-thread").scrollTop = $("rv-thread").scrollHeight; scrollToEnd = false;   // first open: newest message
    }
    if ($("rv-panel").classList.contains("open") && state && state.status === "unread") post("status", {status: "read"});
  };
  $("rv-x").onclick = () => $("rv-panel").classList.remove("open");
  $("rv-save").onclick = () => {
    if (files.some(f => !f.path)) return alert("Wait until the files are uploaded.");
    // the files go as a line naming them (paths in the agent's folder): the thread, the queue and the
    // prompt all carry it as text, and the agent opens them with Read
    const text = [$("rv-text").value.trim(), files.length ? "Attached files: " + files.map(f => f.path).join(", ") : ""]
      .filter(Boolean).join("\n\n");
    if (!text && !notePins.length) return;   // sticky notes alone: the box may be empty
    $("rv-text").value = "";
    files = []; showFiles();
    scrollToEnd = true;   // show the message just sent
    post("comment", Object.assign({text}, pinned ? {selection: pinned} : {}, notePins.length ? {notes: notePins} : {}));
    pin(null);
    notePins = []; showNotePins();
  };

  // Files dragged onto the page: dropped anywhere, they open the panel and are saved in the agent's
  // pasted/ at once (attach, attachments.py), shown as chips above the box until the message goes.
  // dragover/drop are cancelled on the whole window, so a drop never makes the browser open the file
  // in place of the page (and lose the message being typed).
  const FILES_MAX = 5, FILE_MB = 20;   // attachments.FILE_MAX
  const isFileDrag = e => e.dataTransfer && [...e.dataTransfer.types].includes("Files");
  const kb = n => n < 1 << 20 ? Math.max(1, Math.round(n / 1024)) + " KB" : (n / (1 << 20)).toFixed(1) + " MB";
  function showFiles() {
    $("rv-files").style.display = files.length ? "flex" : "none";
    $("rv-files").innerHTML = files.map((f, i) =>
      `<span class="rv-file${f.path ? "" : " up"}" title="${attr(f.path || "uploading…")}"><span>📄 ${esc(f.name)}</span>` +
      `<i>${f.path ? kb(f.size) : "uploading…"}</i><button data-i="${i}" title="Don't send this file">&times;</button></span>`).join("");
  }
  $("rv-files").addEventListener("click", e => {
    const b = e.target.closest("[data-i]");
    if (b) files.splice(+b.dataset.i, 1), showFiles();   // the saved copy stays in pasted/
  });
  // A PNG, JPEG or WebP image is downscaled here to at most MAX_PX on its long side (about what Claude
  // looks at; more only costs tokens), on white (a window screenshot's transparent shadow would turn black
  // as JPEG). It keeps its type, except that a PNG still over 1 MB becomes JPEG when that is smaller.
  // GIF (may be animated), SVG and the rest go as they are.
  const MAX_PX = 1568, SCALABLE = /^image\/(png|jpeg|webp)$/;
  function shrink(file) {
    if (!SCALABLE.test(file.type) || !window.createImageBitmap) return Promise.resolve(file);
    return createImageBitmap(file).then(bmp => {
      const k = MAX_PX / Math.max(bmp.width, bmp.height);
      if (k >= 1) return file;
      const c = document.createElement("canvas"), g = c.getContext("2d");
      c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k);
      g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height);
      g.drawImage(bmp, 0, 0, c.width, c.height);
      const blob = (type, q) => new Promise(ok => c.toBlob(ok, type, q));
      return blob(file.type, file.type === "image/png" ? undefined : 0.9)
        .then(b => b && (file.type !== "image/png" || b.size <= 1 << 20) ? b :
          blob("image/jpeg", 0.85).then(j => !b || (j && j.size < b.size) ? j : b))
        .then(b => {
          if (!b) return file;
          const ext = {"image/jpeg": ".jpg", "image/webp": ".webp"}[b.type] || ".png";
          return new File([b], file.name.replace(/\.[^.]*$/, "") + ext, {type: b.type});
        });
    }).catch(() => file);   // not decodable here: the server still gets the original
  }
  function attach(list) {
    const room = FILES_MAX - files.length;
    if (list.length > room) alert("At most " + FILES_MAX + " files per message: " + (list.length - Math.max(room, 0)) + " left out.");
    [...list].slice(0, Math.max(room, 0)).forEach(orig => {
      if (!orig.size && !orig.type) return alert(orig.name + ": a folder can't be attached; drop the files in it.");
      const f = {name: orig.name, size: orig.size, path: null};
      files.push(f);
      const drop = msg => { files = files.filter(x => x !== f); showFiles(); alert(msg); };
      shrink(orig).then(file => {
        if (file.size > FILE_MB << 20) return drop(file.name + " is over " + FILE_MB + " MB.");
        f.name = file.name; f.size = file.size;
        const reader = new FileReader();
        reader.onerror = () => drop(file.name + " couldn't be read.");
        reader.onload = () => api("attach", {name: file.name, data: reader.result.slice(reader.result.indexOf(",") + 1)})
          .then(r => {
            if (r.error) throw new Error(r.error);
            f.path = r.path; showFiles();
          })
          .catch(err => drop(file.name + ": " + err.message));
        reader.readAsDataURL(file);
      });
    });
    showFiles();
  }
  // ⌘V / Ctrl+V of an image (a screenshot, an image copied in a browser or an editor) attaches it.
  // The paste event's clipboardData works over plain http (navigator.clipboard.read() needs https).
  // A clipboard that also holds plain text is left alone: a file copied in Finder or Explorer comes
  // as its name plus its icon, and the name is what should paste.
  $("rv-text").addEventListener("paste", e => {
    const cd = e.clipboardData;
    const got = cd ? [...cd.items].filter(i => i.kind === "file").map(i => i.getAsFile()).filter(Boolean) : [];
    if (!got.length || [...cd.types].includes("text/plain")) return;
    e.preventDefault();
    attach(got.map(x => x.name && x.name !== "image.png" ? x :
      new File([x], "screenshot." + ((x.type.split("/")[1] || "png").replace("jpeg", "jpg")), {type: x.type})));
  });
  // 📎: pick files the same way
  $("rv-attach").onclick = () => $("rv-pick").click();
  $("rv-pick").onchange = () => { attach($("rv-pick").files); $("rv-pick").value = ""; $("rv-text").focus(); };
  let dragDepth = 0;
  window.addEventListener("dragenter", e => {
    if (!isFileDrag(e)) return;
    dragDepth++;
    $("rv-panel").classList.add("open", "rv-dragging"); openedChat();
  });
  window.addEventListener("dragleave", e => {
    if (isFileDrag(e) && --dragDepth <= 0) dragDepth = 0, $("rv-panel").classList.remove("rv-dragging");
  });
  window.addEventListener("dragover", e => { if (isFileDrag(e)) e.preventDefault(), e.dataTransfer.dropEffect = "copy"; });
  window.addEventListener("drop", e => {
    if (!isFileDrag(e)) return;
    e.preventDefault();
    dragDepth = 0;
    $("rv-panel").classList.remove("rv-dragging");
    if (e.dataTransfer.files.length) attach(e.dataTransfer.files), $("rv-text").focus();
  });
  // Enter sends (the Send handler stays the one path); Shift+Enter is a newline, and so is Enter while an
  // IME is composing or while the schedule editor is open. While the agent is busy the message is queued.
  $("rv-text").addEventListener("keydown", e => {
    if (e.key !== "Enter" || e.shiftKey || e.isComposing || e.keyCode === 229) return;
    e.preventDefault();
    if (!schedEditing() && !$("rv-save").disabled) $("rv-save").click();
  });
  $("rv-model").onchange = () => post("model", {model: $("rv-model").value});
  $("rv-autocompact").onchange = () => {
    const ac = $("rv-autocompact");
    if (ac.value === "now") { ac.value = state.auto_compact; scrollToEnd = true; post("compact", {}); return; }   // an action, not a setting
    post("autocompact", {limit: +ac.value});
  };
  // Schedule…: the editor in the footer, for a new schedule or one from the list (edit). Schedules are held
  // on the server (agents.py), so they go even if this tab is closed. The server checks the fields and
  // says when it would run next (op "preview"), by its own clock and time zone.
  const sched = {id: null, kind: "once", days: [], fromBox: false, sessTouched: false};
  const schedEditing = () => $("rv-sedit").style.display === "block";
  const schedClose = () => { $("rv-sedit").style.display = "none"; };
  const schedFields = () => ({kind: sched.kind, date: $("rv-sdate").value, days: sched.days, time: $("rv-stime").value,
    session: (document.querySelector("input[name=rv-ssess]:checked") || {}).value});
  let previewTimer = null;
  function schedPreview() {
    clearTimeout(previewTimer);
    previewTimer = setTimeout(() => api("schedule", Object.assign({op: "preview"}, schedFields())).then(r => {
      $("rv-snext").className = r.error ? "err" : "";
      $("rv-snext").textContent = r.error || "Next: " + r.next.join(", ");
    }), 250);
  }
  function schedShow() {
    document.querySelectorAll("#rv-skind button").forEach(b => b.classList.toggle("on", b.dataset.kind === sched.kind));
    document.querySelectorAll("#rv-sdays button").forEach(b => b.classList.toggle("on", sched.days.includes(+b.dataset.day)));
    $("rv-sdaterow").style.display = sched.kind === "once" ? "" : "none";
    $("rv-sdaysrow").style.display = sched.kind === "weekly" ? "" : "none";
    // a once goes into this chat like Send later did; repeating ones start fresh like Repeat did, unless picked
    if (!sched.sessTouched)
      document.querySelector(`input[name=rv-ssess][value=${sched.kind === "once" ? "continue" : "fresh"}]`).checked = true;
    $("rv-stz").textContent = sched.kind === "hourly" ? "every hour at this minute" : "server time (" + (state.tz || "?") + ")";
    schedPreview();
  }
  function schedOpen(s) {   // s: an entry of state.schedules to edit; none: a new one
    const [day, hm] = state.now.split(" ");
    if (s) {
      Object.assign(sched, {id: s.id, kind: s.kind, days: (s.days || []).slice(), fromBox: false, sessTouched: true});
      $("rv-sdate").value = s.date || day;
      $("rv-stime").value = s.time;
      $("rv-stext").value = s.text;
      document.querySelector(`input[name=rv-ssess][value=${s.session}]`).checked = true;
    } else {
      // Once, at the next full hour by the server's clock; the message from the box, else the last one sent
      const next = new Date(day + "T" + hm.slice(0, 2) + ":00:00"), p = n => String(n).padStart(2, "0");
      next.setHours(next.getHours() + 1);
      const box = $("rv-text").value.trim(), last = state.thread.filter(m => m.role === "user").pop();
      Object.assign(sched, {id: null, kind: "once", days: [(next.getDay() + 6) % 7], fromBox: !!box, sessTouched: false});
      $("rv-sdate").value = next.getFullYear() + "-" + p(next.getMonth() + 1) + "-" + p(next.getDate());
      $("rv-stime").value = p(next.getHours()) + ":00";
      $("rv-stext").value = box || (last ? last.text : "");
    }
    $("rv-sedit").style.display = "block";
    schedShow();
    $("rv-stext").focus();
  }
  $("rv-sched").onclick = () => schedEditing() && !sched.id ? schedClose() : schedOpen();
  $("rv-skind").addEventListener("click", e => {
    const b = e.target.closest("[data-kind]");
    if (b) sched.kind = b.dataset.kind, schedShow();
  });
  $("rv-sdays").addEventListener("click", e => {
    const b = e.target.closest("[data-day]");
    if (!b) return;
    const d = +b.dataset.day;
    sched.days = sched.days.includes(d) ? sched.days.filter(x => x !== d) : sched.days.concat(d).sort((x, y) => x - y);
    schedShow();
  });
  ["rv-sdate", "rv-stime"].forEach(id => $(id).addEventListener("input", schedPreview));
  document.querySelectorAll("input[name=rv-ssess]").forEach(r => r.onchange = () => { sched.sessTouched = true; });
  $("rv-ssave").onclick = () => {
    const text = $("rv-stext").value.trim();
    if (!text) return alert("Write the message to send.");
    // text selected in the page goes with a new once only (a repeating one would quote stale lines)
    const body = Object.assign(schedFields(), {text}, sched.id ? {id: sched.id} : {},
      pinned && sched.kind === "once" && !sched.id ? {selection: pinned} : {});
    api("schedule", body).then(r => {
      if (r.error) return alert(r.error);
      if (sched.fromBox && text === $("rv-text").value.trim()) { $("rv-text").value = ""; pin(null); }
      schedClose(); scrollToEnd = true; refresh();
    });
  };
  $("rv-scancel").onclick = schedClose;
  $("rv-slist").addEventListener("click", e => {
    const b = e.target.closest("[data-op]");
    if (!b) return;
    if (b.dataset.op === "edit") return schedOpen(state.schedules.find(s => s.id === b.dataset.sid));
    if (b.dataset.op === "delete" && !confirm("Delete this scheduled message?")) return;
    post("schedule", {op: b.dataset.op, id: b.dataset.sid});
  });
  $("rv-status").onclick = () => {
    if ($("rv-status").classList.contains("tog")) post("status", {status: state.status === "unread" ? "read" : "unread"});
  };
  $("rv-ctx").onclick = () => $("rv-costbox").innerHTML && $("rv-costbox").classList.toggle("open");
  $("rv-costbox").onclick = e => {    // a histogram bar: jump to its answers, largest first, one per click
    const bar = e.target.closest(".rv-hbin");
    if (!bar || bar.disabled) return;
    const is = bar.dataset.is.split(","), k = +(bar.dataset.k || 0) % is.length;
    bar.dataset.k = k + 1;
    const msg = $("rv-thread").querySelector(`.rv-msg[data-i="${is[k]}"]`);
    if (!msg) return;
    msg.scrollIntoView({block: "start", behavior: "smooth"});
    msg.classList.add("rv-flash");
    setTimeout(() => msg.classList.remove("rv-flash"), 1500);
  };
  $("rv-new").onclick = () => { scrollToEnd = true; post("newchat", {}); };
  // Move… (agent_move.py): the new path, with the New agent box's folder autocomplete and a live check;
  // then a confirm filled from a dry run (what changes), then the move, and the page at its new place
  let mvN = 0;
  const mvTo = () => $("rv-mto").value.trim().replace(/^\/+|\/+$/g, "");
  const mvSay = (text, bad) => { $("rv-mcheck").textContent = text; $("rv-mcheck").className = bad ? "bad" : "ok"; };
  function mvCheck() {
    const n = ++mvN;
    $("rv-mgo").disabled = true;
    fetch("/_review/dirs?prefix=" + encodeURIComponent($("rv-mto").value)).then(r => r.json()).then(list => {
      if (n === mvN && Array.isArray(list)) $("rv-mdirs").innerHTML = list.map(d => `<option value="${esc(d)}">`).join("");
    }, () => {});
    api("move", {to: mvTo(), dry_run: "check"}).then(r => {
      if (n !== mvN) return;
      mvSay(r.error || "OK", !!r.error);
      $("rv-mgo").disabled = !!r.error;
    }, () => {});
  }
  $("rv-move").onclick = () => {
    if (!$("rv-mbox").classList.toggle("open")) return;
    $("rv-mto").value = AGENT;
    $("rv-mto").select();
    mvCheck();
  };
  $("rv-mto").addEventListener("input", mvCheck);
  $("rv-mcancel").onclick = () => $("rv-mbox").classList.remove("open");
  $("rv-mgo").onclick = () => {
    const to = mvTo();
    $("rv-mgo").disabled = true;
    mvSay("Looking at what changes (the pages that link here)…");
    api("move", {to, dry_run: "plan"}).then(r => {
      if (r.error) return mvSay(r.error, true);
      const p = r.plan, mb = b => (b / 1048576).toFixed(1) + " MB";
      const tr = p.transcripts.filter(t => t.copied), links = p.links.pages;
      const lines = [`Move ${p.from} → ${p.to}`,
        `• ${p.agents.length} agent${p.agents.length > 1 ? "s" : ""}: ${p.agents.join(", ")}`,
        `• chat, session and grants carried over (${p.records} record${p.records === 1 ? "" : "s"})`,
        `• Claude transcripts copied: ${tr.length}, ${mb(tr.reduce((s, t) => s + t.bytes, 0))} (the old copies are deleted after the first run there that replies)`];
      if (p.colleague_of.length) lines.push(`• colleague of: ${p.colleague_of.join(", ")} (updated)`);
      lines.push("• favorites, shares, highlights: updated");
      if (links.length) lines.push(`• links rewritten: ${links.reduce((s, x) => s + x.links, 0)} in ${links.map(x => x.page).join(", ")}`);
      if (p.links.skipped.length) lines.push(`! not rewritten (its agent is working): ${p.links.skipped.join(", ")}`);
      if (!confirm(lines.join("\n"))) { $("rv-mgo").disabled = false; return mvSay("OK"); }
      mvSay("Moving…");
      api("move", {to}).then(r => r.error ? mvSay(r.error, true) : (location.href = r.url));
    }, () => mvSay("The server didn't answer", true));
  };
  $("rv-close").onclick = () => post("status", {status: $("rv-close").classList.contains("on") ? "read" : "closed"});
  $("rv-cancel").onclick = () => { if (confirm("Stop this agent?")) { scrollToEnd = true; post("cancel", {}); } };
  // one grant per rule, however many times it was refused (S1)
  const grant = always => post("grant", {rules: [...new Set(state.denials.filter(d => !d.blocked).flatMap(d => d.rules))], always});
  // Highlight the blocks that differ from index.html as it was before the agent's latest edit:
  // a leaf block (paragraph, list item, cell, heading, image...) whose content isn't in the old copy.
  let mathDone = false;   // the page's math is typeset (mathReady() below): the first highlight() and notes wait for it
  const BLOCKS = "p,li,h1,h2,h3,h4,h5,h6,pre,blockquote,figcaption,caption,td,th,dt,dd,summary,img,svg,video,iframe,div";
  const SKIP = "#dirai-status,#dirai-host,[id^=rv-],[id^=na-],.rv-removed,.rv-del,.dirai-colls,script,style";   // #dirai-host, .dirai-colls: added by the server
  const sig = el => el.tagName + "|" + (/^(IMG|VIDEO|IFRAME)$/.test(el.tagName) ? el.getAttribute("src")
    // a diagram (inlined by the server): all of it, so a redraw with the same labels is marked too
    // (without the line stamps and version the server writes on the owner's page, not on the old copy:
    // sel_stamp.py; an edit above a diagram moves its lines, which isn't a change of the diagram)
    : el.tagName === "SVG" || el.tagName === "svg" ? [...el.attributes].filter(a => a.name !== "class" && !/^data-dirai-(l|v|prefix)$/.test(a.name))
      .map(a => a.name + "=" + a.value).join(" ") + ">" + el.innerHTML.replace(/ data-dirai-l="\d+"/g, "")
    : textSig(el));
  // A block's text, with math compared by its TeX source. The page has its math typeset by KaTeX (whose
  // text is MathML + TeX + glyphs) while the old copy is never rendered (still $..$), so an unchanged
  // block with math would never match and be marked after every run. Each typeset formula becomes its
  // TeX (KaTeX keeps it in an annotation), the delimiters are dropped on both sides, and in a block with
  // math all whitespace too (the delimiters may sit on their own lines).
  const MATH_DELIM = /\$\$?|\\[()[\]]/g, TEX_ANY = /\$|\\[([]/;
  // typeset math: KaTeX's output and MathJax 3's (each formula's outermost element)
  const MATHBOX = ".katex-display,.katex,mjx-container,.MathJax";
  const outerMath = el => [...el.querySelectorAll(MATHBOX)].filter(k => !k.parentElement.closest(MATHBOX) || !el.contains(k.parentElement.closest(MATHBOX)));
  function mathTex(k) {   // a typeset formula's TeX: KaTeX keeps it in an annotation, MathJax 3 in its list of math items
    const a = k.querySelector('annotation[encoding="application/x-tex"]');
    if (a) return a.textContent;
    try { for (const it of window.MathJax.startup.document.math) if (it.typesetRoot === k) return it.math; } catch (e) { /* no MathJax 3 */ }
    return k.textContent;
  }
  function textSig(el) {
    const ks = outerMath(el);
    let c = el;
    if (ks.length || el.querySelector("[id^=rv-]")) {
      c = el.cloneNode(true);
      outerMath(c).forEach((k, i) => k.replaceWith(mathTex(ks[i])));   // the same formulas, in the same order
      c.querySelectorAll("[id^=rv-]").forEach(x => x.remove());   // the panel's own parts (the favorite star in the h1) aren't the page's text
    }
    const t = c.textContent;
    return ks.length || TEX_ANY.test(t) ? t.replace(MATH_DELIM, "").replace(/\s+/g, "") : t.replace(/\s+/g, " ").trim();
  }
  // A formula is part of its block, never a block of its own: KaTeX draws stretchy parts (\underbrace,
  // \left|, CD arrows...) as inline <svg>, and MathJax may draw a whole formula as one. Those would be
  // leaves that never match the untypeset old copy (marked after every run), and the block holding them
  // would no longer be a leaf (an edit in it never marked).
  const hasBlock = el => !!el.querySelector(BLOCKS) && [...el.querySelectorAll(BLOCKS)].some(d => !d.closest(MATHBOX));
  // the folder's files (files.js) aren't part of index.html: never compared with it
  const leaves = root => [...root.querySelectorAll(BLOCKS)].filter(el =>
    !el.closest(SKIP + ",#dirai-files," + MATHBOX) && !(el.parentElement && el.parentElement.closest("svg")) &&
    !hasBlock(el) && (el.textContent.trim() || /^(IMG|VIDEO|IFRAME|svg|SVG)$/.test(el.tagName)));
  function highlight() {
    fetch("/_review/prev?agent=" + encodeURIComponent(AGENT)).then(r => r.ok ? r.text() : null).then(old => {
      if (old === null) return drawNotes();
      const before = leaves(new DOMParser().parseFromString(old, "text/html").body);
      const free = {};     // signature -> indexes of old blocks not yet matched to a current one
      before.forEach((el, i) => (free[sig(el)] = free[sig(el)] || []).push(i));
      const twin = new Map();   // old block -> the current block with the same content
      const now = leaves(document.body);
      const changed = now.filter(el => {
        const k = free[sig(el)];
        return k && k.length ? (twin.set(before[k.shift()], el), false) : true;
      });
      // An old block gone from between two kept ones that a changed block there mostly repeats was
      // edited: mark the words in it instead (and it is not shown as removed)
      const pos = new Map(now.map((el, i) => [el, i])), edited = new Set();
      let lo = -1, run = [];
      const pair = hi => {
        run.forEach(o => {
          const c = changed.find(el => !edited.has(el) && pos.get(el) > lo && pos.get(el) < hi && el.tagName === o.tagName && wordMarks(o, el));
          if (c) edited.add(c), twin.set(o, c);
        });
        run = [];
      };
      before.forEach(o => {
        if (!twin.has(o)) return run.push(o);
        pair(pos.get(twin.get(o)));
        lo = pos.get(twin.get(o));
      });
      pair(now.length);
      changed.forEach(el => el.classList.add(edited.has(el) ? "rv-edited" : "rv-changed"));
      const removed = showRemoved(before, twin);
      if (changed.length || removed) $("rv-hl").style.display = "";
      undoButtons();
      drawNotes();   // the sticky notes over the change marks (wordMarks split text nodes)
    }).catch(() => drawNotes());
  }
  // Word diff of an edited block (old copy o, current el): if they share enough words, wrap the added
  // words in el in .rv-ins and put the removed ones, struck through, where they were (.rv-del); true then.
  function wordMarks(o, el) {
    // math (rendered, or TeX not rendered yet, which wrapping would break): the whole block
    const MATH = "mjx-container,.MathJax,.katex,math,svg", TEX = /\\\(|\\\[|\$\$|\\begin\{/;
    // (el itself too: HTML marks put inside an <svg>'s text aren't drawn, so its words would vanish)
    if (el.matches(MATH) || o.matches(MATH) || el.querySelector(MATH) || o.querySelector(MATH) || TEX.test(el.textContent) || TEX.test(o.textContent)) return false;
    const tok = t => t.match(/\s+|\S+/g) || [];
    const a = tok(o.textContent), b = tok(el.textContent), n = a.length, m = b.length;
    if (!n || !m || n * m > 4e6 || n > 60000 || m > 60000) return false;
    const same = (x, y) => x === y || (!x.trim() && !y.trim());
    const L = Array.from({length: n + 1}, () => new Uint16Array(m + 1));   // longest common run of words
    for (let i = n - 1; i >= 0; i--)
      for (let j = m - 1; j >= 0; j--) L[i][j] = same(a[i], b[j]) ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
    const ins = [], dels = [];   // [start, end) in el's text; {at, text}
    let i = 0, j = 0, off = 0, kept = 0;
    while (i < n || j < m) {
      if (i < n && j < m && same(a[i], b[j])) kept += !!b[j].trim(), off += b[j++].length, i++;
      else if (i < n && (j === m || L[i + 1][j] >= L[i][j + 1])) {   // (removed words before the added ones)
        const last = dels[dels.length - 1];
        if (last && last.at === off) last.text += a[i]; else dels.push({at: off, text: a[i]});
        i++;
      } else {
        const last = ins[ins.length - 1];
        if (last && last[1] === off) last[1] += b[j].length; else ins.push([off, off + b[j].length]);
        off += b[j++].length;
      }
    }
    const text = el.textContent, I = ins.filter(([s, e]) => text.slice(s, e).trim()), D = dels.filter(d => d.text.trim());
    // rewritten rather than edited (half its words new, or changed in many places): the whole block is yellow
    const words = t => t.filter(x => x.trim()).length;
    if (kept < 0.5 * Math.max(words(a), words(b)) || I.length + D.length > 2 + kept / 10) return false;
    const nodes = [], w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) nodes.push(w.currentNode);
    let start = 0;
    nodes.forEach((t, k) => {
      const s = t.data, end = start + s.length, last = k === nodes.length - 1;
      const mine = D.filter(d => d.at >= start && (d.at < end || last && d.at === end));
      const cuts = new Set([0, s.length]);
      I.forEach(r => r.forEach(x => x > start && x < end && cuts.add(x - start)));
      mine.forEach(d => cuts.add(d.at - start));
      if (!mine.length && !I.some(([x, y]) => x < end && y > start)) return start = end;
      const pts = [...cuts].sort((x, y) => x - y), frag = document.createDocumentFragment();
      pts.forEach((p, q) => {
        const at = start + p;
        mine.filter(d => d.at === at).forEach(d => {
          const x = document.createElement("del");
          x.className = "rv-del", x.textContent = d.text.replace(/\s+/g, " ");
          frag.appendChild(x);
        });
        const piece = q + 1 < pts.length ? s.slice(p, pts[q + 1]) : "";
        if (!piece) return;
        if (I.some(([x, y]) => x <= at && at < y)) {
          const x = document.createElement("span");
          x.className = "rv-ins", x.textContent = piece;
          frag.appendChild(x);
        } else frag.appendChild(document.createTextNode(piece));
      });
      t.replaceWith(frag);
      start = end;
    });
    return true;
  }
  // Undo (or Redo) on each block of the latest run's changes, at the upper left of its highlight:
  // the server marked where each block starts (<template data-dirai-block>, page_undo.py)
  let undoPlace = null;
  const undoObs = new ResizeObserver(() => undoPlace && undoPlace());
  function undoButtons() {
    const marks = [...document.body.querySelectorAll("template[data-dirai-block]")];
    const all = [...document.body.querySelectorAll("*")];
    const shown = el => el.getClientRects().length > 0;   // none inside a closed <details>
    const buttons = marks.map((m, n) => {
      const from = all.indexOf(m), to = n + 1 < marks.length ? all.indexOf(marks[n + 1]) : all.length;
      const own = all.slice(from + 1, to);
      // its highlight (or the red box of what it removed, put just before or after the mark); else what follows it
      let prev = m.previousElementSibling;
      while (prev && prev.tagName === "TEMPLATE") prev = prev.previousElementSibling;
      const at = (m.hasAttribute("data-undone") ? null : own.find(el => el.matches(".rv-changed,.rv-edited,.rv-removed") && shown(el))
        || (prev && prev.matches(".rv-removed") ? prev : null))
        || all.slice(from + 1).find(el => shown(el) && !el.closest(SKIP + ",template,.rv-undo,#dirai-files"));
      if (!at) return null;
      const redo = m.hasAttribute("data-undone"), b = document.createElement("button");
      b.className = "rv-undo" + (redo ? " rv-redo" : "");
      b.innerHTML = redo ? "Redo &#8631;" : "&#8630; Undo";
      b.title = redo ? "Bring back this change by the agent's latest run" : "Put this part of index.html back as it was before the agent's latest run";
      b.disabled = !!state && (state.status === "working" || state.status === "queued") && !(state.watching || []).length;
      b.onclick = () => api("undo", {block: +m.dataset.diraiBlock}).then(r => {
        if (r.error) return alert(r.error);
        keepOpen();
        location.reload();
      });
      document.body.appendChild(b);
      if (redo) at.classList.add("rv-undone");   // where the undone block is now
      return [b, at];
    }).filter(Boolean);
    const place = () => buttons.forEach(([b, at]) => {
      const r = at.getBoundingClientRect(), list = at.tagName === "LI" && at.parentElement;   // left of its number
      const left = list ? Math.min(r.left, list.getBoundingClientRect().left) : r.left;
      b.style.top = Math.max(0, r.top + scrollY - 2) + "px";   // in the margin, just left of its top line
      b.style.left = Math.max(0, left + scrollX - b.offsetWidth - 6) + "px";
    });
    place();
    undoPlace = buttons.length ? place : null;   // one observer and listener, also after updatePage()
    if (buttons.length && !undoButtons.on) undoButtons.on = true, undoObs.observe(document.body), addEventListener("resize", () => undoPlace && undoPlace());
  }
  // Typeset the math in el with the page's own KaTeX auto-render (its default delimiters) or MathJax 3, if it has one
  function typeset(el) {
    try {
      if (typeof window.renderMathInElement === "function") window.renderMathInElement(el, {throwOnError: false});
      else if (window.MathJax && typeof window.MathJax.typesetPromise === "function") window.MathJax.typesetPromise([el]).catch(() => {});
    } catch (e) { /* left as TeX */ }
  }
  // Old blocks with no current twin were removed: show each run of them, collapsed, after the
  // current twin of the old block just before it (or before the first kept block, if none is before).
  function showRemoved(before, twin) {
    let runs = 0, run = [], after = null;
    const placed = new Map();   // spot -> the last box put after it
    const flush = next => {
      if (!run.length) return;
      const box = document.createElement("details");
      box.className = "rv-removed";
      box.innerHTML = `<summary>Removed (${run.length} block${run.length === 1 ? "" : "s"})</summary><div></div>`;
      run.forEach(el => {
        // a cell, list item... out of its table or list: keep only what's inside it
        const part = /^(TD|TH|LI|DT|DD|CAPTION|FIGCAPTION|SUMMARY)$/.test(el.tagName) ? document.createElement("div") : document.importNode(el, false);
        el.childNodes.forEach(n => part.appendChild(document.importNode(n, true)));
        part.querySelectorAll("script").forEach(x => x.remove());
        [part, ...part.querySelectorAll("[id]")].forEach(x => x.removeAttribute("id"));   // the page's ids stay unique
        // an old inline diagram can't pass for the current one (notes, selections look them up by source)
        const SRC = ["data-dirai-src", "data-dirai-prefix", "data-dirai-v"];
        [part, ...part.querySelectorAll("[data-dirai-src]")].forEach(x => SRC.forEach(a => x.removeAttribute(a)));
        box.lastChild.appendChild(part);
      });
      // never inside a table, or a <details> that may be closed; runs after the same spot keep their order
      const spot = el => el.closest("table") || el.closest("details") || el;
      if (after) { const at = spot(after); (placed.get(at) || at).after(box); placed.set(at, box); }
      else if (next) spot(next).before(box);
      else document.body.prepend(box);
      typeset(box);   // the old copy was never typeset: its math is still raw TeX
      runs++, run = [];
    };
    before.forEach(el => {
      if (twin.has(el)) { flush(twin.get(el)); after = twin.get(el); }
      else run.push(el);
    });
    flush(null);
    return runs;
  }
  $("rv-hl").onclick = () => {
    $("rv-hl").textContent = document.body.classList.toggle("rv-nohl") ? "Show changes" : "Hide changes";
  };

  // Links in the agent's replies: [text](#id) scrolls the page to that part of index.html (opening any
  // closed <details> around it) and flashes it. #changes steps through the latest run's changed parts;
  // #file:<name>:<line> goes to a line of a file shown at the end (files.js). Headings without an id
  // get one from their text, by the rule the agents' instructions give (agent_prompts.py).
  const slug = t => t.toLowerCase().replace(/^\s*[\d.]+\s+/, "").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  const headingIds = () => document.querySelectorAll("h1,h2,h3,h4,h5,h6").forEach(h => {
    const id = slug(h.textContent);
    if (h.id || !id || h.closest(SKIP + ",#dirai-files")) return;
    let n = 1;
    while (document.getElementById(n > 1 ? id + "-" + n : id)) n++;
    h.id = n > 1 ? id + "-" + n : id;
  });
  headingIds();
  const JUMP = /\[([^\]\n]+)\]\(#([^()\s"'<>]+)\)/g;   // on escaped text: the label is escaped already
  const jumpLinks = text => esc(text).replace(JUMP, (all, label, id) => `<a class="rv-jump" href="#${id}" data-jump="${id}">${label}</a>`);
  const GONE = "Not on this page: renamed or removed since, or added after this tab loaded (reload it)";
  let changeAt = -1;
  function jumpTarget(id) {
    if (id === "changes") {
      const marks = ".rv-changed,.rv-edited,.rv-removed";
      const all = [...document.querySelectorAll(marks)].filter(el => !el.parentElement.closest(marks));
      return all.length ? all[changeAt = (changeAt + 1) % all.length] : null;
    }
    const f = id.match(/^file:(.+?)(?::(\d+))?$/);
    if (f) {
      const box = [...document.querySelectorAll("#dirai-files details[data-file]")].find(d => d.dataset.file === f[1]);
      if (!box || !f[2]) return box || null;
      const n = +f[2];
      return [...box.querySelectorAll("[data-line]")].find(el => +el.dataset.line <= n && n <= +(el.dataset.lineEnd || el.dataset.line)) || box;
    }
    const el = document.getElementById(id);
    return el && !el.closest(SKIP + ",#rv-btn,#rv-ask") ? el : null;
  }
  // ids that aren't on the page show as dotted text, not dead links (#changes and files load later)
  function markBroken(box) {
    box.querySelectorAll(".rv-jump").forEach(a => {
      if (a.dataset.jump !== "changes" && !a.dataset.jump.startsWith("file:") && !jumpTarget(a.dataset.jump))
        a.classList.add("rv-broken"), a.title = GONE;
    });
  }
  // A reply longer than about 8 lines (60 characters each) shows its start, faded, with a "more" toggle:
  // the details belong in index.html (agent_prompts.py asks for 3 lines). Expanded replies stay expanded.
  const LONG = 8, expanded = new Set();
  const rows = t => t.split("\n").reduce((n, l) => n + Math.max(1, Math.ceil(l.length / 60)), 0);
  function replyHtml(m) {
    const body = jumpLinks(m.text);
    if (rows(m.text) <= LONG) return body;
    const open = expanded.has(m.time);
    return `<div class="rv-body${open ? "" : " rv-clip"}">${body}</div><button class="rv-more" data-more="${attr(m.time)}">${open ? "less" : "more"}</button>`;
  }
  $("rv-thread").addEventListener("click", e => {
    const b = e.target.closest(".rv-more");
    if (!b) return;
    const open = b.previousElementSibling.classList.toggle("rv-clip") === false;
    if (open) expanded.add(b.dataset.more); else expanded.delete(b.dataset.more);
    b.textContent = open ? "less" : "more";
  });
  $("rv-thread").addEventListener("click", e => {
    const a = e.target.closest(".rv-jump");
    if (!a) return;
    e.preventDefault();
    const el = jumpTarget(a.dataset.jump);
    if (!el) return a.classList.add("rv-broken"), a.title = a.dataset.jump === "changes" ? "No changes are highlighted on this page" : GONE;
    if (a.dataset.jump === "changes" && document.body.classList.contains("rv-nohl")) $("rv-hl").click();
    go(el);
  });
  function go(el) {   // open the <details> around el, scroll to it and flash it
    if (el.tagName === "DETAILS") el.open = true;
    for (let d = el.parentElement && el.parentElement.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) d.open = true;
    el.scrollIntoView({behavior: "smooth", block: "center"});
    el.classList.remove("rv-flash"), void el.offsetWidth, el.classList.add("rv-flash");   // restart the flash
    setTimeout(() => el.classList.remove("rv-flash"), 1900);
  }
  // The first comparison and the first sticky notes wait for the page's math to be typeset: panel.js runs
  // while the page is still parsed, and KaTeX (a deferred script, auto-render in its onload or at
  // DOMContentLoaded) or MathJax typesets later. Otherwise the marks depend on which comes first, and a
  // note that splits a text node of raw TeX leaves that formula untypeset.
  function mathReady() {
    const parsed = new Promise(res => document.readyState === "loading" ? addEventListener("DOMContentLoaded", () => res(), {once: true}) : res());
    const cap = ms => new Promise(res => setTimeout(res, ms));   // never wait for long
    return parsed.then(() => new Promise(res => setTimeout(res, 0))).then(() => {   // after the page's own DOMContentLoaded handlers
      const mj = window.MathJax && window.MathJax.startup && window.MathJax.startup.promise;
      if (mj) return Promise.race([mj.catch(() => {}), cap(10000)]);
      // KaTeX loaded async, or typeset at window load: wait for the load event
      const katexScript = [...document.scripts].some(s => /katex|auto-render/i.test(s.src));
      if (katexScript && !document.querySelector(".katex") && document.readyState !== "complete")
        return Promise.race([new Promise(res => addEventListener("load", () => res(), {once: true})), cap(10000)]);
    });
  }
  mathReady().then(() => { mathDone = true; highlight(); });

  // The page updates itself: when a run ends (dirai:run-done) and index.html changed, its new content
  // replaces the old in place. The panel, what is typed in it, the scroll position and which <details>
  // are open stay; the highlights, Undo buttons and heading ids are redone. A page with scripts of its
  // own (plotly, MathJax...) can't be swapped like that: it reloads, the panel kept open (or, with a
  // message being typed, the toast offers the reload).
  const ME = document.currentScript.src.replace(/[^/?#]*([?#].*)?$/, "");   // DirAI's scripts are served from here
  const KEEP = "script,style,#rv-btn,#rv-ask,#rv-addnote,#rv-notepop,#rv-panel,#rv-toast,#dirai-files,[id^=na-],.rv-undo";
  const ownScript = s => s.type === "application/json" ||
    !!s.getAttribute("src") && new URL(s.getAttribute("src"), location.href).href.startsWith(ME);
  const pageNodes = body => [...body.childNodes].filter(n => !(n.nodeType === 1 && n.matches(KEEP)) && (n.nodeType === 1 || n.textContent.trim()));
  // what a change is measured on: the page's own nodes, without the server's status bar and colleagues list
  const pageKey = doc => pageNodes(doc.body).map(n => n.nodeType !== 1 ? n.textContent.trim() :
    n.matches("#dirai-status,#dirai-host,.dirai-colls") ? "" : n.outerHTML).join("\n");
  const fetchPage = () => fetch(location.href, {cache: "no-store"}).then(r => r.ok ? r.text() : null)
    .then(t => t && new DOMParser().parseFromString(t, "text/html")).catch(() => null);
  let pageSeen = null, updateTimer = null, toastTimer = null;   // pageSeen: pageKey of the page this tab shows
  fetchPage().then(d => { if (d && pageSeen === null) pageSeen = pageKey(d); });
  function toast(msg, label, action) {
    $("rv-toastmsg").textContent = msg;
    $("rv-toastgo").textContent = label;
    $("rv-toastgo").onclick = () => { $("rv-toast").style.display = "none"; action(); };
    $("rv-toast").style.display = "flex";
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => $("rv-toast").style.display = "none", 15000);
  }
  $("rv-toastx").onclick = () => $("rv-toast").style.display = "none";
  const keepOpenReload = () => {
    keepOpen();
    location.reload();
  };
  function busyInPage() {   // the owner is selecting text in the page, typing in a field of it, or in the Share popover
    if (shareOpen()) return true;
    const s = window.getSelection(), a = document.activeElement, inPanel = n => n && (n.nodeType === 1 ? n : n.parentElement).closest("#rv-panel");
    return s && !s.isCollapsed && !inPanel(s.anchorNode) || a && a.matches("input,textarea,select,[contenteditable]") && !inPanel(a);
  }
  function updatePage() {
    clearTimeout(updateTimer);
    if (busyInPage()) return updateTimer = setTimeout(updatePage, 3000);   // after they stop
    fetchPage().then(doc => {
      if (!doc) return;
      const key = pageKey(doc), ps = doc.querySelector('script[src="/_review/panel.js"][data-v]');
      if (key === pageSeen) return ps && (pageV = ps.dataset.v);   // index.html didn't change: nothing happens (same lines)
      const newV = ps ? ps.dataset.v : "";
      if (busyInPage()) return updateTimer = setTimeout(updatePage, 3000);
      const own = [...doc.querySelectorAll("script")].every(ownScript) && [...document.querySelectorAll("script")].every(ownScript);
      if (!own) return $("rv-text").value.trim() ? toast("Page updated", "Reload", keepOpenReload) : keepOpenReload();
      try { swap(doc); } catch (e) { return keepOpenReload(); }
      pageSeen = key, pageV = newV;
      toast("Page updated", "Show changes", () => {
        if (document.body.classList.contains("rv-nohl")) $("rv-hl").click();
        changeAt = -1;
        const el = jumpTarget("changes");
        if (el) go(el);
      });
    });
  }
  function swap(doc) {
    const dkey = d => d.id || ((d.querySelector(":scope > summary") || d).textContent.replace(/\s+/g, " ").trim().slice(0, 120));
    const pageDetails = () => [...document.querySelectorAll("details")].filter(d => !d.closest(SKIP + ",#dirai-files"));
    const wasOpen = new Map(pageDetails().map(d => [dkey(d), d.open]));
    const x = scrollX, y = scrollY;
    const old = pageNodes(document.body), frag = document.createDocumentFragment();
    pageNodes(doc.body).forEach(n => frag.appendChild(document.importNode(n, true)));
    if (old.length) old[0].before(frag); else document.body.prepend(frag);
    old.forEach(n => n.remove());
    document.querySelectorAll(".rv-undo").forEach(b => b.remove());
    undoPlace = null;
    if (doc.title) document.title = doc.title;
    pageDetails().forEach(d => { const k = dkey(d); if (wasOpen.has(k)) d.open = wasOpen.get(k); });
    headingIds();
    $("rv-hl").style.display = "none";
    changeAt = -1;
    highlight();
    if (state) render.shownPerms = null, render(state);   // the permissions list at the end of the card
    $("rv-thread").querySelectorAll(".rv-jump.rv-broken").forEach(a => { a.classList.remove("rv-broken"); a.title = ""; });
    markBroken($("rv-thread"));
    scrollTo(x, y);
  }
  document.addEventListener("dirai:run-done", () => updatePage());

  // Text the owner selects in index.html goes with their next message (quoted, with the nearest heading;
  // the server adds the source lines). Selecting while the panel is open attaches it right away;
  // otherwise the "Ask AI about this" button next to the selection does. Text only.
  const SEL_MAX = 4000;
  let pinned = null;
  const lineCount = t => t.split("\n").filter(l => l.trim()).length;
  function selHtml(sel) {
    const where = (sel.file ? ` · ${esc(sel.file)}` : "") + (sel.heading ? ` · near "${esc(sel.heading)}"` : "") +
      (sel.lines ? ` · line${sel.lines[0] === sel.lines[1] ? " " + sel.lines[0] : "s " + sel.lines[0] + "–" + sel.lines[1]}` : "");
    return `<details class="rv-sel"><summary>📎 Selected text (${lineCount(sel.text)} line${lineCount(sel.text) === 1 ? "" : "s"})${where}</summary>` +
      `<div class="rv-quote">${esc(sel.text)}</div></details>`;
  }
  function pin(sel) {
    pinned = sel;
    const chip = $("rv-chip");
    chip.style.display = sel ? "flex" : "none";
    if (!sel) return chip.innerHTML = "";
    chip.innerHTML = `<details><summary>📎 "${esc(sel.text.replace(/\s+/g, " ").slice(0, 70))}${sel.text.length > 70 ? "…" : ""}" ` +
      `(${sel.file ? esc(sel.file) + ", " : ""}${lineCount(sel.text)} line${lineCount(sel.text) === 1 ? "" : "s"}${sel.cut ? ", cut to " + SEL_MAX + " characters" : ""})</summary>` +
      `<div class="rv-quote">${esc(sel.text)}</div></details><button id="rv-unsel" title="Don't send the selection">&times;</button>`;
    $("rv-unsel").onclick = () => pin(null);
  }
  // {text, heading} of a selection in index.html, or {text, file, lines, rendered} of one in a file of
  // the folder shown at its end (files.js: every line, or rendered .md block, carries its numbers); else null
  function indexSelection() {
    const s = window.getSelection();
    if (!s || s.isCollapsed || !s.rangeCount) return null;
    const r = s.getRangeAt(0), node = n => n.nodeType === 1 ? n : n.parentElement;
    if ([r.startContainer, r.endContainer].some(n => !node(n) || node(n).closest(SKIP + ",#rv-btn,#rv-ask"))) return null;
    let text = s.toString().replace(/[ \t]+\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
    if (!text) return null;
    const cut = text.length > SEL_MAX;
    if (cut) text = text.slice(0, SEL_MAX);
    // a chart's hover panel sits at the end of <body>: placed at the figure it belongs to (data-dirai-for)
    const tip = node(r.startContainer).closest("[data-dirai-for]"), tipFig = tip && document.getElementById(tip.dataset.diraiFor);
    let heading = "";
    document.querySelectorAll("h1,h2,h3,h4,h5,h6").forEach(h => {
      if (!h.closest(SKIP) && h.compareDocumentPosition(tipFig || r.startContainer) & Node.DOCUMENT_POSITION_FOLLOWING)
        heading = h.textContent.replace(/\s+/g, " ").trim().slice(0, 200);
    });
    const line = n => node(n).closest("#dirai-files [data-line]");
    const first = line(r.startContainer);
    let last = line(r.endContainer);
    // a selection that ends at the very start of a line (triple click, dragging to the line's edge) ends on the one before
    if (last && last !== first && r.endOffset === 0) {   // (skipping a box of removed lines)
      let prev = last.previousElementSibling;
      while (prev && !prev.dataset.line) prev = prev.previousElementSibling;
      if (prev) last = prev;
    }
    const file = el => el && el.closest("details[data-file]").dataset.file;
    if (first || last) {
      if (!first || !last || file(first) !== file(last)) return null;   // half in a file, or across two
      // a rendered .md block spans lines (data-line-end); the server narrows them to the selected text
      return {text, heading: "", file: file(first), lines: [+first.dataset.line, +(last.dataset.lineEnd || last.dataset.line)],
              rendered: !!first.dataset.rendered, cut, rect: r.getBoundingClientRect()};
    }
    // in a diagram the server put inline (svg_inline.py): the file it came from, whose lines the agent gets
    const fig = node(r.startContainer).closest("svg[data-dirai-src]");
    const where = Object.assign({text, heading, cut, rect: r.getBoundingClientRect()}, placeOf(r, tip, tipFig));
    return fig ? Object.assign(where, {file: fig.getAttribute("data-dirai-src"), svg: true}) : where;
  }
  // Where in its source a selection on the page is (proposal 84), so the server needn't search the whole
  // page for its text: at: [line of the element it starts in, line of the next element after the one it
  // ends in (0: none), the file's version] from the server's line stamps (sel_stamp.py; in an inline
  // diagram, lines of its x.svg); oid: the nearest element id; key (+ tip): a chart node's id (Mermaid
  // data-id, or a script's data-dirai-key) and whether it is the node's hover panel; caption: its
  // figure's caption (the files that draw it); cont: the other source it runs into; diagram: in an
  // <svg> written in index.html or drawn by a script; box: the id of what holds that svg (sticky notes).
  const srcOf = el => el.closest("svg[data-dirai-src]");
  const outerSvg = el => { let s = el.closest("svg"), p; while (s && s.parentElement && (p = s.parentElement.closest("svg"))) s = p; return s; };
  const stampOf = el => { const s = el.getAttribute("data-dirai-l"); return s === null ? null : +s; };
  function placeOf(r, tip, tipFig) {
    const node = n => n.nodeType === 1 ? n : n.parentElement;
    const el0 = node(r.startContainer), el1 = node(r.endContainer), box = srcOf(el0), out = {};
    const a = el0.closest("[data-dirai-l]"), b = el1.closest("[data-dirai-l]");
    const v = box ? box.getAttribute("data-dirai-v") : pageV;
    if (a && v && srcOf(a) === box) {
      const end = b && srcOf(b) === box ? b : a;
      let lmax = 0;
      for (const x of (box || document.body).querySelectorAll("[data-dirai-l]")) {
        const p = end.compareDocumentPosition(x);
        if (p & Node.DOCUMENT_POSITION_FOLLOWING && !(p & Node.DOCUMENT_POSITION_CONTAINED_BY) && srcOf(x) === box) { lmax = stampOf(x); break; }
      }
      out.at = [stampOf(a), lmax, v];
      if (b && srcOf(b) !== box) out.cont = srcOf(b) ? srcOf(b).getAttribute("data-dirai-src") : "index.html";
    }
    const svg = outerSvg(el0), keyEl = tip || el0.closest("[data-dirai-key]") || (svg && el0.closest("[data-id]"));
    if (keyEl && (keyEl === tip || keyEl.hasAttribute("data-dirai-key") || svg && svg.contains(keyEl))) {
      out.key = (keyEl.dataset.diraiKey || keyEl.dataset.id || "").slice(0, 200);
      if (tip) out.tip = true;
    }
    if (!out.key) for (let e = el0; e && e !== document.body; e = e.parentElement) {
      if (!e.id || e.matches(SKIP)) continue;
      const p = (e.closest("svg[data-dirai-prefix]") || e).getAttribute("data-dirai-prefix");
      out.oid = (p && e.id.startsWith(p) ? e.id.slice(p.length) : e.id).slice(0, 200);
      break;
    }
    if (svg && !box) {
      out.diagram = true;
      const hold = svg.parentElement && svg.parentElement.closest("[id]");
      if (hold && !hold.matches(SKIP)) out.box = hold.id;
    }
    const f = (tipFig || el0).closest("figure"), cap = f && f.querySelector("figcaption");
    if (cap) out.caption = cap.textContent.replace(/\s+/g, " ").trim().slice(0, 600);
    return out;
  }
  function onSelect() {
    const sel = indexSelection(), ask = $("rv-ask"), add = $("rv-addnote");
    if (!sel) return ask.style.display = add.style.display = "none";
    const x = Math.min(sel.rect.right + scrollX, scrollX + innerWidth - 300), y = sel.rect.bottom + scrollY + 6 + "px";
    add.sel = Object.assign(sel, noteContext());   // + Sticky note: also with the panel open
    add.style.top = y;
    add.style.display = "block";
    if ($("rv-panel").classList.contains("open")) {
      ask.style.display = "none";
      add.style.left = x + "px";
      return pin(sel);
    }
    ask.style.left = x + "px";
    ask.style.top = y;
    ask.style.display = "block";
    ask.sel = sel;
    add.style.left = x + ask.offsetWidth + 6 + "px";
  }
  document.addEventListener("mouseup", () => setTimeout(onSelect));   // after the click clears or sets it
  document.addEventListener("keyup", e => { if (e.shiftKey) onSelect(); });
  $("rv-ask").onmousedown = e => e.preventDefault();   // keep the selection in index.html
  $("rv-ask").onclick = () => {
    pin($("rv-ask").sel); $("rv-ask").style.display = $("rv-addnote").style.display = "none";
    if (!$("rv-panel").classList.contains("open")) $("rv-btn").click();
    $("rv-text").focus();
  };

  // Sticky notes (notes.py, kept in the agent's .notes.json): + Sticky note on a selection adds one;
  // each is drawn as a yellow mark with its number, its text in a pop-up on hover (or tap); the panel's
  // Sticky notes list has them all, and Send notes puts the open ones in the next message as chips
  // (× on a chip leaves that note out; the box may stay empty). After the run the server marks each
  // from the agent's "<n>: done|open" lines: blue = sent, grey ✓ = done (gone after the next run).
  let noteList = [], notesShown = null, moved = new Set();
  // requests between agents (proposal 77) are notes too, but not on the page's text: the Requests bar has them
  const isReq = n => !!(n.to || n.from);
  const pageNotes = () => noteList.filter(n => !isReq(n));
  // drawn in the page's text, or in a diagram (drawSvgNote: one the server put inline, or one in index.html
  // or drawn by a script, held by the element n.box); the others (in a file of the Files section) are listed only
  const onText = n => !n.file && !n.box && !isReq(n);
  const inDiagram = n => !isReq(n) && (n.file ? !!n.svg : !!n.box);
  const NOTE_CTX = 32;   // characters (whitespace removed) of page text kept before and after a note's text
  const squash = s => s.replace(/\s+/g, "");
  // compared without case: a selection holds text as shown, which CSS may have capitalised (text-transform)
  const lower1 = c => { const l = c.toLowerCase(); return l.length === c.length ? l : c; };
  const lowered = s => Array.from(s, lower1).join("");
  // the page's text nodes a note can sit in (not the panel, the Files section, diagrams or math)
  const NOTE_SKIP = SKIP + ",#dirai-files,svg,.katex,mjx-container,textarea,select,button";
  function pageText() {
    const nodes = [], offs = [];
    let str = "";
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {acceptNode: n =>
      n.parentElement && !n.parentElement.closest(NOTE_SKIP) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT});
    while (w.nextNode()) {
      const t = w.currentNode, d = t.data;
      for (let i = 0; i < d.length; i++) if (!/\s/.test(d[i])) str += lower1(d[i]), nodes.push(t), offs.push(i);
    }
    return {str, nodes, offs};
  }
  // the page text just before and after the current selection, to tell copies of the same phrase apart:
  // before/after (whitespace removed) for findNote() and the server, near (as shown) for the agent to read.
  // Read from the same text findNote() later searches: pageText()'s, or in a diagram, the diagram's
  // (drawSvgNote()); never the text of a <script> or <style> (a Range's toString() has it).
  const NOTE_NEAR = 80;
  function noteContext() {
    const s = window.getSelection();
    if (!s || !s.rangeCount) return {};
    const r = s.getRangeAt(0), el = r.startContainer.nodeType === 1 ? r.startContainer : r.startContainer.parentElement;
    const root = el && outerSvg(el), skip = root ? "script,style,.rv-svgpin" : NOTE_SKIP;
    let bf = "", af = "";
    const w = document.createTreeWalker(root || document.body, NodeFilter.SHOW_TEXT, {acceptNode: n =>
      n.parentElement && !n.parentElement.closest(skip) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT});
    try {
      while (w.nextNode()) {
        const t = w.currentNode;
        if (t === r.startContainer || t === r.endContainer) {
          if (t === r.startContainer) bf += t.data.slice(0, r.startOffset);
          if (t === r.endContainer) af += t.data.slice(r.endOffset);
          continue;
        }
        const p = r.comparePoint(t, 0);
        if (p < 0) bf += t.data; else if (p > 0) af += t.data;
        if (bf.length > 4000) bf = bf.slice(-1000);
        if (af.length > 1000) break;
      }
    } catch (e) { return {}; }
    const one = x => x.replace(/\s+/g, " ");
    return {before: squash(bf).slice(-NOTE_CTX), after: squash(af).slice(0, NOTE_CTX),
            near: [one(bf).slice(-NOTE_NEAR).trimStart(), one(af).slice(0, NOTE_NEAR).trimEnd()]};
  }
  // [start, end) of note n in the page text: the copy whose neighbours match best; null if gone.
  // A selection's text can lack page text in between (a code table's line numbers with user-select:none,
  // hidden rows): then its first and last NOTE_KEY characters are matched, the end near the start.
  const NOTE_KEY = 24;
  function findNote(pt, n) {
    const key = lowered(squash(n.text));
    if (!key) return null;
    const bf = lowered(squash(n.before || "")), af = lowered(squash(n.after || ""));
    let best = null, score = -1;
    const rate = (i, j) => {   // how well the page around [i, j) matches the note's neighbours
      let s = 0, t = 0;
      while (s < bf.length && pt.str[i - 1 - s] === bf[bf.length - 1 - s]) s++;
      while (t < af.length && pt.str[j + t] === af[t]) t++;
      if (s + t > score) score = s + t, best = [i, j];
    };
    for (let i = pt.str.indexOf(key); i >= 0; i = pt.str.indexOf(key, i + 1)) rate(i, i + key.length);
    if (best || key.length < 2 * NOTE_KEY) return best;
    const head = key.slice(0, NOTE_KEY), tail = key.slice(-NOTE_KEY), span = 2 * key.length + 200;
    for (let i = pt.str.indexOf(head); i >= 0; i = pt.str.indexOf(head, i + 1)) {
      const j = pt.str.indexOf(tail, i + head.length);
      if (j >= 0 && j + tail.length - i <= span) rate(i, j + tail.length);
    }
    return best;
  }
  function wrapNote(pt, [a, b], n) {
    const parts = new Map();   // text node -> [first, last] offsets of the note in it
    for (let k = a; k < b; k++) {
      const p = parts.get(pt.nodes[k]);
      if (p) p[1] = pt.offs[k]; else parts.set(pt.nodes[k], [pt.offs[k], pt.offs[k]]);
    }
    const marks = [];
    parts.forEach(([x, y], t) => {
      const mid = x > 0 ? t.splitText(x) : t;
      if (y - x + 1 < mid.data.length) mid.splitText(y - x + 1);
      const m = document.createElement("mark");
      m.className = "rv-note " + n.state + (n.noanswer ? " noanswer" : ""), m.dataset.note = n.id;
      mid.replaceWith(m), m.appendChild(mid);
      marks.push(m);
    });
    const last = marks[marks.length - 1];
    if (last) last.classList.add("rv-nend"), last.dataset.n = n.n;
  }
  // A note whose text is gone (the agent rewrote it) gets a pin, a numbered mark holding no text, at the
  // first of: where the text was (between the words that were around it, or next to one side of them
  // when that side is there once), where the agent said it changed it (--at), its heading. null: list only.
  const NOTE_SIDE = 8;   // characters of a neighbour, at least, to look for
  function notePlace(pt, n) {
    const bf = lowered(squash(n.before || "")), af = lowered(squash(n.after || ""));
    const all = s => { const out = []; if (s.length >= NOTE_SIDE) for (let i = pt.str.indexOf(s); i >= 0; i = pt.str.indexOf(s, i + 1)) out.push(i); return out; };
    const B = all(bf).map(i => i + bf.length), A = all(af);
    let k = B.find(b => A.some(a => a >= b && a - b < 4000));
    if (k === undefined) k = B.length === 1 ? B[0] : A.length === 1 ? A[0] : undefined;
    if (k !== undefined && k < pt.str.length) return {node: pt.nodes[k], off: pt.offs[k], where: "where its text was"};
    const ans = (n.thread || []).filter(e => e.at).pop(), at = n.at || ans && ans.at;
    const el = at && !/^#?file:/.test(at) && jumpTarget(at.replace(/^#/, ""));
    if (el && !el.closest(SKIP)) return {el, where: "where the agent changed it"};
    const h = n.heading && [...document.querySelectorAll("h1,h2,h3,h4,h5,h6")].find(x => !x.closest(SKIP) && x.textContent.trim() === n.heading.trim());
    return h ? {el: h, end: true, where: "under its heading"} : null;
  }
  function pinNote(place, n) {
    const m = document.createElement("mark");
    m.className = "rv-note rv-nend rv-moved " + n.state + (n.noanswer ? " noanswer" : "");
    m.dataset.note = n.id, m.dataset.n = n.n, m.dataset.where = place.where;
    if (place.node) {
      const rest = place.off > 0 ? place.node.splitText(place.off) : place.node;
      rest.parentNode.insertBefore(m, rest);
    } else if (place.end) place.el.append(m);
    else if (place.el.matches("table,thead,tbody,tr,ul,ol,dl,pre,svg")) place.el.before(m);
    else place.el.prepend(m);
  }
  function undrawNotes() {
    const parents = new Set();
    document.querySelectorAll("mark.rv-note").forEach(m => { parents.add(m.parentNode); m.replaceWith(...m.childNodes); });
    parents.forEach(p => p.isConnected && p.normalize());
    document.querySelectorAll(".rv-svgpin").forEach(g => g.remove());
    document.querySelectorAll("tspan.rv-svgnote").forEach(t => { parents.add(t.parentNode); t.replaceWith(...t.childNodes); });
    parents.forEach(p => p.isConnected && p.normalize());
  }
  // A note on a diagram the server put inline (svg_inline.py): no <mark> in SVG, so its words go in a
  // <tspan> with a highlight (a stroke under the letters), and a numbered badge goes after their <text>.
  // The diagram's text stays the same. False if the text isn't there.
  // A note on an <svg> written in index.html or drawn by the page's script (a Mermaid chart, n.box: the id
  // of what holds it) is drawn the same way; its words in HTML (a Mermaid label in a <foreignObject>)
  // get a <mark>, as on the page.
  // The inline diagram drawn from file, on the page itself: not a copy in the panel's parts (the old
  // drawing in a Removed box after a run that redrew it)
  const liveFig = file => [...document.querySelectorAll("svg[data-dirai-src]")].find(s => s.getAttribute("data-dirai-src") === file && !s.closest(SKIP));
  function drawSvgNote(n) {
    let figs;
    if (n.file) figs = [liveFig(n.file)].filter(Boolean);
    else {
      const hold = n.box && document.getElementById(n.box);
      figs = !hold ? [] : hold.matches("svg") ? [hold] : [...hold.querySelectorAll("svg")].filter(s => !s.parentElement.closest("svg") && !s.closest(SKIP));
    }
    if (!figs.length) return false;
    const nodes = [], offs = [];
    let str = "";
    figs.forEach(fig => {
      const w = document.createTreeWalker(fig, NodeFilter.SHOW_TEXT, {acceptNode: t =>
        t.parentElement && !t.parentElement.closest("script,style,.rv-svgpin") ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT});
      while (w.nextNode()) {
        const t = w.currentNode;
        for (let i = 0; i < t.data.length; i++) if (!/\s/.test(t.data[i])) str += lower1(t.data[i]), nodes.push(t), offs.push(i);
      }
    });
    const at = findNote({str, nodes, offs}, n);
    if (!at) return false;
    // the note's part of each text node in a <tspan> (no x/y: the text is laid out as before)
    const parts = new Map(), els = [];
    for (let k = at[0]; k < at[1]; k++) {
      const p = parts.get(nodes[k]);
      if (p) p[1] = offs[k]; else parts.set(nodes[k], [offs[k], offs[k]]);
    }
    parts.forEach(([x, y], t) => {
      const mid = x > 0 ? t.splitText(x) : t;
      if (y - x + 1 < mid.data.length) mid.splitText(y - x + 1);
      const html = mid.parentElement.namespaceURI !== "http://www.w3.org/2000/svg";
      const el = html ? document.createElement("mark") : document.createElementNS("http://www.w3.org/2000/svg", "tspan");
      el.setAttribute("class", (html ? "rv-note " : "rv-svgnote ") + n.state + (n.noanswer ? " noanswer" : ""));
      el.dataset.note = n.id;
      mid.replaceWith(el), el.appendChild(mid);
      els.push(el);
    });
    const last = els[els.length - 1];
    if (last.tagName === "MARK") {   // numbered as on the page
      last.classList.add("rv-nend");
      last.dataset.n = n.n;
      return true;
    }
    try {
      const b = (last.closest("text") || last).getBBox(), NS = "http://www.w3.org/2000/svg", g = document.createElementNS(NS, "g");
      g.setAttribute("class", "rv-svgpin " + n.state + (n.noanswer ? " noanswer" : ""));
      g.dataset.note = n.id;
      const label = (n.state === "done" ? "✓" : "") + n.n, wd = 7 * label.length + 6;
      g.innerHTML = `<rect x="${b.x + b.width + 2}" y="${b.y + b.height / 2 - 7}" width="${wd}" height="14" rx="7"/>` +
        `<text x="${b.x + b.width + 2 + wd / 2}" y="${b.y + b.height / 2 + 4}" text-anchor="middle">${esc(label)}</text>`;
      (last.closest("text") || last).after(g);
    } catch (e) { /* not rendered (display:none): the highlight alone */ }
    return true;
  }
  // the mark of a note on the page or in a diagram (the first one)
  const noteMark = id => document.querySelector(`mark.rv-note[data-note="${CSS.escape(id)}"],.rv-svgnote[data-note="${CSS.escape(id)}"]`);
  // marks in the page for the notes on index.html text and on inline diagrams (notes in a file are listed only)
  function drawNotes() {
    if (!mathDone) return drawNoteList(), renderRequests();   // marks only once the math is typeset (the first highlight() draws them)
    undrawNotes();
    moved = new Set();
    const onPage = noteList.filter(onText);
    if (onPage.length) {
      // found on one reading of the page text, then wrapped from the last on the page to the first, so
      // splitting a text node leaves the offsets before it right; a note overlapping one already wrapped
      // is searched again on the page as it now is
      let pt = pageText();
      const found = [];
      onPage.forEach(n => { const at = findNote(pt, n); if (at) found.push([at, n]); else moved.add(n.id); });
      found.sort((x, y) => y[0][0] - x[0][0]);
      let low = Infinity;
      found.forEach(([at, n]) => {
        if (at[1] > low) pt = pageText(), at = findNote(pt, n);
        if (!at) return moved.add(n.id);
        wrapNote(pt, at, n);
        low = Math.min(low, at[0]);
      });
      // the moved ones: a pin each, the page text read again after each (a pin splits a text node)
      noteList.filter(n => moved.has(n.id)).forEach(n => { const p = notePlace(pageText(), n); if (p) pinNote(p, n); });
    }
    noteList.filter(inDiagram).forEach(n => drawSvgNote(n) || moved.add(n.id));
    drawNoteList();
    renderRequests();
    if (noteObs) noteObs.takeRecords();   // the marks just drawn (and the change highlights before them) aren't page changes
    pageLen = document.body.textContent.length;
  }
  // A page can build or rebuild its content with its own script after panel.js drew the notes (a diff
  // viewer that fetches its data, a section unfolded): when the page's nodes change, a note not drawn
  // yet, or whose mark went with the old nodes, is drawn again.
  let pageLen = 0, noteTimer = null;
  const noteObs = window.MutationObserver ? new MutationObserver(recs => {
    if (!noteList.some(n => onText(n) || inDiagram(n))) return;   // (a figure svg_watch.js or a chart's script adds late)
    if (!recs.some(r => { const el = r.target.nodeType === 1 ? r.target : r.target.parentElement; return el && !el.closest(SKIP + ",#rv-notepop"); })) return;
    clearTimeout(noteTimer);
    noteTimer = setTimeout(() => {
      const lost = noteList.some(n => (onText(n) || inDiagram(n)) && !moved.has(n.id) && !noteMark(n.id));
      if (lost || moved.size && document.body.textContent.length !== pageLen) drawNotes();
    }, 300);
  }) : null;
  if (noteObs) noteObs.observe(document.body, {childList: true, subtree: true, characterData: true});
  const noteQuote = (n, k) => n.text.replace(/\s+/g, " ").slice(0, k) + (n.text.length > k ? "…" : "");
  const NSTATE = {open: "open", sent: "sent, waiting for the agent", done: "done"};
  function drawNoteList() {
    const noteList = pageNotes(), open = noteList.filter(n => n.state === "open");
    $("rv-notessum").textContent = "Sticky notes" + (noteList.length ? ` (${noteList.length}${open.length && open.length !== noteList.length ? ", " + open.length + " open" : ""})` : "");
    $("rv-notesend").textContent = `Send ${open.length || ""} note${open.length === 1 ? "" : "s"}`.replace("  ", " ");
    $("rv-notesend").disabled = !open.length;
    $("rv-noteclear").style.display = noteList.some(n => n.state === "done") ? "" : "none";
    // the open and sent ones first (the list shows 4 rows, then scrolls), the done ones after, each by number
    $("rv-notelist").innerHTML = noteList.length ? noteList.slice().sort((x, y) => (x.state === "done") - (y.state === "done") || x.n - y.n).map(n =>
      `<div class="rv-nitem ${n.state}" data-nid="${attr(n.id)}"><b>${n.n}</b>` +
      `<span data-nop="go" title="${attr(n.text + (n.note ? "\n\n" + n.note : ""))}">${n.note ? esc(n.note.replace(/\s+/g, " ")) + " · " : ""}<i>“${esc(noteQuote(n, 60))}”</i></span>` +
      `<i>${n.file ? esc(n.file) + (n.lines ? ":" + n.lines[0] : "") + " · " : moved.has(n.id) ? "moved · " : ""}${n.noanswer ? "no answer" : n.state}</i>` +
      `<button data-nop="edit">edit</button><button data-nop="state">${n.state === "done" ? "reopen" : "done"}</button>` +
      `<button data-nop="delete" title="Delete">&times;</button></div>`).join("")
      : '<div class="rv-meta">None yet: select text on the page, then + Sticky note.</div>';
  }
  function renderNotes(list) {
    const key = JSON.stringify(list);
    if (key === notesShown) return;
    notesShown = key, noteList = list;
    notePins = notePins.filter(id => list.some(n => n.id === id && n.state !== "done"));
    showNotePins();
    drawNotes();
  }
  const noteApi = body => api("notes", body).then(r => {
    if (r.error) alert(r.error);
    if (r.notes) renderNotes(r.notes);
  });
  // what a note keeps of its selection (notes.py _clean)
  const NOTE_FIELDS = ["text", "heading", "file", "lines", "svg", "rendered", "before", "after", "near", "at", "oid", "key",
                       "tip", "diagram", "caption", "cont", "box"];
  $("rv-addnote").onmousedown = e => e.preventDefault();   // keep the selection
  $("rv-addnote").onclick = () => {
    const sel = $("rv-addnote").sel;
    $("rv-addnote").style.display = $("rv-ask").style.display = "none";
    if (!sel) return;
    if (pinned === sel) pin(null);   // the panel was open: it is a note, not a selection for this message
    noteEditor(`New sticky note on “${noteQuote(sel, 60)}”`, "", {left: sel.rect.left + scrollX, top: sel.rect.bottom + scrollY + 6}, note => {
      window.getSelection().removeAllRanges();
      noteApi({op: "add", note: Object.assign(Object.fromEntries(NOTE_FIELDS.filter(k => sel[k] !== undefined).map(k => [k, sel[k]])), {note})});
    });
  };
  // The note typed in a box in the note's pop-up, where the text is (no browser dialog): Save or
  // Ctrl/⌘+Enter keeps it, Cancel or Esc drops it; an empty note is fine (the agent looks at the text).
  // While it is open, hovering other marks leaves it alone.
  let editing = false;
  function noteEditor(title, value, at, save) {
    const pop = $("rv-notepop");
    clearTimeout(popTimer);
    editing = true;
    pop.innerHTML = `<div class="rv-meta">${esc(title)}</div><textarea id="rv-notetext" placeholder="Your note (may stay empty: then the agent just looks at this text)"></textarea>` +
      `<div class="rv-row"><button data-ned="save">Save</button> <button data-ned="cancel">Cancel</button> <span class="rv-meta">Ctrl+Enter saves, Esc cancels</span></div>`;
    pop.style.left = Math.max(scrollX + 4, Math.min(at.left, scrollX + innerWidth - 330)) + "px";
    pop.style.top = at.top + "px";
    pop.style.display = "block";
    const ta = $("rv-notetext"), done = keep => {
      editing = false;
      const t = ta.value;
      hidePop();
      if (keep) save(t.trim());
    };
    ta.value = value;
    ta.focus();
    ta.onkeydown = e => {
      e.stopPropagation();   // the page's own key shortcuts (n / p in a diff viewer) don't fire while typing
      if (e.key === "Escape") done(false);
      else if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) e.preventDefault(), done(true);
    };
    pop.querySelector('[data-ned="save"]').onclick = () => done(true);
    pop.querySelector('[data-ned="cancel"]').onclick = () => done(false);
  }
  function noteOp(id, op) {
    const n = noteList.find(x => x.id === id);
    if (!n) return;
    hidePop();
    if (op === "go") {
      const el = noteMark(id) || (n.svg ? liveFig(n.file)
        : n.file && jumpTarget("file:" + n.file + (n.lines ? ":" + n.lines[0] : "")));
      return el && go(el);
    }
    if (op === "delete") return noteApi({op: "delete", id});
    if (op === "state") return noteApi({op: "state", id, state: n.state === "done" ? "open" : "done"});
    // the box at the note's mark, or (a note in a file, or moved) near the top of the window
    const m = noteMark(id), r = m && m.getBoundingClientRect();
    const at = r && r.bottom > 0 && r.top < innerHeight ? {left: r.left + scrollX, top: r.bottom + scrollY + 4}
      : {left: scrollX + Math.max(8, innerWidth / 2 - 160), top: scrollY + 80};
    if (op === "edit") noteEditor(`Note ${n.n} on “${noteQuote(n, 60)}”`, n.note || "", at, t => noteApi({op: "edit", id, note: t}));
    // a reply to the agent on the note (E4): saved there, the note open again for the next Send (E5a)
    if (op === "reply") noteEditor(`Reply on note ${n.n} (goes with your next Send)`, "", at, t => t && noteApi({op: "reply", id, text: t}));
  }
  $("rv-notelist").addEventListener("click", e => {
    const b = e.target.closest("[data-nop]"), row = b && b.closest("[data-nid]");
    if (row) noteOp(row.dataset.nid, b.dataset.nop);
  });
  // the pop-up of a note: on hover over its mark (and a tap on a touch screen)
  let popTimer = null;
  const hidePop = () => { clearTimeout(popTimer); editing = false; $("rv-notepop").style.display = "none"; };
  function showPop(m) {
    const n = noteList.find(x => x.id === m.dataset.note), pop = $("rv-notepop");
    if (!n || editing) return;
    clearTimeout(popTimer);
    pop.dataset.nid = n.id;
    // the note, then its exchange: the agent's answers (with "changed here" when it said where) and your replies
    const thread = n.thread && n.thread.length ? n.thread : n.answer ? [{who: "agent", text: n.answer, at: n.at}] : [];
    pop.innerHTML = `<div class="rv-meta">Note ${n.n} · ${n.noanswer ? "no answer from the agent: open again" : NSTATE[n.state] || n.state}</div>` +
      (m.dataset.where ? `<div class="rv-meta">Its text is gone from the page (changed): pinned ${esc(m.dataset.where)}. It was on “${esc(noteQuote(n, 80))}”</div>` : "") +
      (n.note ? esc(n.note) : '<i class="rv-meta">no note: the agent just looks at this text</i>') +
      thread.map(e => `<div class="rv-nans ${e.who === "owner" ? "owner" : "agent"}"><b>${e.who === "owner" ? "You" : "Agent"}${e.state ? " (" + esc(e.state) + ")" : ""}:</b> ${jumpLinks(e.text)}` +
        (e.at ? ` <a class="rv-jump" href="${attr(e.at)}" data-jump="${attr(e.at.replace(/^#/, ""))}">changed here →</a>` : "") + `</div>`).join("") +
      `<div class="rv-row"><button data-nop="reply" title="Answer the agent on this note; it goes with your next Send">reply</button>` +
      `<button data-nop="edit">edit</button><button data-nop="state">${n.state === "done" ? "reopen" : "done"}</button>` +
      `<button data-nop="delete">delete</button></div>`;
    const r = m.getBoundingClientRect();
    pop.style.left = Math.max(scrollX + 4, Math.min(r.left + scrollX, scrollX + innerWidth - 330)) + "px";
    pop.style.top = r.bottom + scrollY + 4 + "px";
    pop.style.display = "block";
  }
  const NOTE_HIT = "mark.rv-note,.rv-svgnote,.rv-svgpin";
  document.addEventListener("mouseover", e => {
    const m = e.target.closest && e.target.closest(NOTE_HIT);
    if (m) return showPop(m);
    if (editing || e.target.closest && e.target.closest("#rv-notepop")) return clearTimeout(popTimer);
    if ($("rv-notepop").style.display === "block") clearTimeout(popTimer), popTimer = setTimeout(hidePop, 400);
  });
  document.addEventListener("click", e => {
    const m = e.target.closest && e.target.closest(NOTE_HIT);
    if (m && window.getSelection().isCollapsed) showPop(m);
  });
  $("rv-notepop").addEventListener("click", e => {
    const a = e.target.closest(".rv-jump");
    if (a) {   // "changed here →", or a [link](#id) in an answer
      e.preventDefault();
      const el = jumpTarget(a.dataset.jump);
      if (!el) return a.classList.add("rv-broken"), a.title = GONE;
      return hidePop(), go(el);
    }
    const b = e.target.closest("[data-nop]");
    if (b) noteOp($("rv-notepop").dataset.nid, b.dataset.nop);
  });
  // E3a: the reply of a run that had notes starts with "Notes: ✓1 ○2 3?"; a number scrolls to its note and opens it
  function notesResultHtml(list) {
    return `<div class="rv-npoint">Notes: ${list.map(r => `<a class="rv-nres ${r.noanswer ? "noanswer" : r.state}" data-nres="${attr(r.id)}" href="#" ` +
      `title="${r.noanswer ? "no answer: open again" : r.state}: open the note">${r.state === "done" ? "✓" : r.noanswer ? "?" : "○"}${r.n}</a>`).join("")}` +
      ` <span class="rv-meta">(answers on the notes)</span></div>`;
  }
  $("rv-thread").addEventListener("click", e => {
    const a = e.target.closest(".rv-nres");
    if (!a) return;
    e.preventDefault();
    const n = noteList.find(x => x.id === a.dataset.nres);
    if (!n) return a.classList.add("rv-broken"), a.title = "This note is gone: deleted (by you, or before 2026-11-17 by a later run)";
    const m = noteMark(n.id);
    if (!m) return noteOp(n.id, "go");   // in a file, or moved: its line, or nothing to show but the list
    go(m);
    setTimeout(() => showPop(m), 400);    // after the scroll
  });
  // Send notes: the open notes go into the message box as chips
  function showNotePins() {
    const box = $("rv-notechips");
    box.style.display = notePins.length ? "flex" : "none";
    box.innerHTML = notePins.map(id => noteList.find(n => n.id === id)).filter(Boolean).map(n =>
      `<span class="rv-nchip" title="${attr(n.text + (n.note ? "\n\n" + n.note : ""))}"><span>📌 ${n.n} · ${esc(n.note ? n.note.replace(/\s+/g, " ").slice(0, 40) : noteQuote(n, 40))}</span>` +
      `<button data-unpin="${attr(n.id)}" title="Leave this note out of this message (it stays open)">&times;</button></span>`).join("");
  }
  $("rv-notechips").addEventListener("click", e => {
    const b = e.target.closest("[data-unpin]");
    if (b) notePins = notePins.filter(id => id !== b.dataset.unpin), showNotePins();
  });
  $("rv-notesend").onclick = () => {
    notePins = pageNotes().filter(n => n.state === "open").sort((x, y) => x.n - y.n).map(n => n.id);
    showNotePins();
    $("rv-text").focus();
  };
  $("rv-noteclear").onclick = () => {
    const k = pageNotes().filter(n => n.state === "done").length;
    if (k && confirm(`Delete the ${k} done note${k === 1 ? "" : "s"} and the agent's answers on them?`)) noteApi({op: "clear"});
  };
  const notesHtml = list => `<details class="rv-sel"><summary>${list.every(n => n.from) ?
      `✉ Request${list.length === 1 ? "" : "s"} ${list.map(n => n.n).join(", ")} from ${[...new Set(list.map(n => n.from))].map(f => agentLink(f, true)).join(", ")}` :
      `📌 Sticky note${list.length === 1 ? "" : "s"} ${list.map(n => n.n).join(", ")}`}</summary>` +
    list.map(n => `<div class="rv-quote"><b>${n.n}</b> “${esc(n.text)}”${n.note ? "\n→ " + esc(n.note) : ""}</div>`).join("") + "</details>";
  // Requests between agents (proposal 77; notes.py entries with "to": this agent asks, "from": it is asked).
  // They aren't on the page's text, so they sit in a Requests bar under the summary card: one chip per
  // pair of agents, its pop-up listing the pair's entries. On a draft: Send ▸ To (only you send), Edit,
  // Reject; on a Send all group not all in: "k of n in · Deliver now". The chat links a run's new drafts here.
  const REQ_SAYS = {draft: "draft: waiting for your Send", sent: "sent, waiting for the answer", done: "answered",
    open: "answered open", rejected: "rejected by you", withdrawn: "withdrawn by you"};
  // the chip's short label (the full one is in its pop-up and tooltip)
  const REQ_SHORT = {draft: "needs your Send", sent: "waiting", done: "answered", open: "answered: open", rejected: "rejected",
    withdrawn: "withdrawn"};
  let reqInfo = {};    // state's request_info: {agent: other agents with open requests to it} (R12)
  const other = n => n.to || n.from;
  const groupOf = n => n.group ? noteList.filter(x => x.to && x.group === n.group) : [];
  function reqSays(n) {
    const g = groupOf(n), k = g.filter(x => x.arrived).length;
    if (n.to && g.length && n.state !== "draft" && g.some(x => !x.delivered)) return `${k} of ${g.length} in`;
    if (n.by_agent) return "withdrawn by this agent";      // its own draft, taken back (T1)
    if (n.to && n.state === "sent" && n.progress) return "in progress: " + n.progress;   // L3: its answer waits for a job
    return n.noanswer ? "no answer" : (n.from && n.state === "sent" ? "sent to this agent" : REQ_SAYS[n.state] || n.state);
  }
  function renderRequests() {
    const reqs = noteList.filter(isReq), mgr = !!(state && state.manager), lvl = mgrLevel();
    let bar = $("rv-requests");
    if (!reqs.length && !mgr) return bar && bar.remove();     // no requests, no team: nothing to manage
    if (!bar) {
      bar = document.createElement("div"), bar.id = "rv-requests";
      const card = document.getElementById("dirai-card");
      if (card) card.after(bar); else (document.querySelector("main") || document.body).prepend(bar);
    }
    const pairs = {};
    reqs.forEach(n => (pairs[other(n)] = pairs[other(n)] || []).push(n));
    const drafts = reqs.filter(n => n.to && n.state === "draft");
    // one box: on a manager it is the Team box (title, switch, this agent's own request chips, then the graph);
    // the ★ Manager switch always sits right after the title (owner, 2026-12-02)
    bar.classList.toggle("mgr", mgr);
    bar.innerHTML = (mgr ? `<b title="The agents linked to this one by requests, and their requests">Team</b>`
      : `<b title="Requests between this agent and others: hover or tap one">Requests</b>`) +
      `<button id="rv-mgr" class="${mgr ? "on" : ""}" title="${mgr ? "Manager on: the Team box shows " + (lvl === "all" ? "every agent linked to this one by requests" :
          `the agents within ${lvl} request link${lvl === 1 ? "" : "s"} of this one`) + ". Click: " + (lvl === "all" ? "turn it off (the team leaves its colleagues)" : `reach ${lvl === 1 ? "2 links" : "all linked agents"}`)
        : "Manager: see the agents that asked this one or that it asked (click again to reach further), and approve or unblock them from here. They also become its read-only colleagues (none of their permissions)"}">${mgr ? "★" : "☆"} Manager${mgr ? " · " + lvl : ""}</button>` +
      // P1 (improvement/agent-notes): on a manager, a pair drawn in the graph has no chip (its edge opens the
      // same pop-up); only pairs the graph doesn't show keep one
      Object.keys(pairs).sort().filter(o => !(mgr && teamView && teamView.nodes.some(n => n.path === o))).map(o => {
      const last = pairs[o][pairs[o].length - 1];
      const says = reqSays(last), short = says === REQ_SAYS[last.state] ? REQ_SHORT[last.state] || says : says;
      return `<span class="rv-rchip ${last.state}" data-pair="${attr(o)}" title="${attr((last.to ? "This agent asked " : "Asked by ") + o + ": " + says)}">` +
        `${last.to ? "→" : "←"} ${agentLink(o, true)} <i>${esc(short)}</i></span>`;
    }).join("") + (drafts.length > 1 ? `<button data-rop="sendall" title="Send all drafts; their answers come back together, when all are in">Send all (${drafts.length})</button>` : "");
    drawTeam.shown = null;          // the box was rewritten: put the graph back in it
    drawTeam();
  }
  function entryHtml(n) {
    const g = groupOf(n), k = g.filter(x => x.arrived).length, info = n.to && n.state === "draft" && (reqInfo[n.to] || []);
    const thread = n.thread && n.thread.length ? n.thread : n.answer ? [{who: n.to, text: n.answer, at: n.at}] : [];
    return `<div class="rv-rentry ${n.state}" data-rid="${attr(n.id)}"><div class="rv-meta"><b>${n.to ? "→ To" : "← From"}</b> · #${n.n} · ${esc(reqSays(n))} · ${esc(n.created || "")}</div>` +
      esc(n.note) + (n.about ? `<div class="rv-meta">about ${esc(n.about)}${n.text ? ": “" + esc(noteQuote(n, 80)) + "”" : ""}</div>` : "") +
      (n.reason ? `<div class="rv-meta">${n.by_agent ? "Its reason" : "Your reason"}: ${esc(n.reason)}</div>` : "") +
      thread.map(e => `<div class="rv-nans ${e.who === "owner" ? "owner" : "agent"}"><b>${e.who === "owner" ? "You" : e.who === "agent" ? "This agent" : "Answer"}${e.state ? " (" + esc(e.state) + ")" : ""}:</b> ${jumpLinks(e.text)}</div>`).join("") +
      (info && info.length ? `<div class="rv-meta">It also has open requests from ${info.map(x => agentLink(x, true)).join(", ")}: check they don't clash.</div>` : "") +
      (n.to && n.state === "draft" ? `<div class="rv-row"><button data-rop="send" class="primary" title="Send it to ${attr(n.to)}: one message starts its run (queued if it is busy)">Send ▸</button>` +
        `<button data-rop="edit">Edit</button><button data-rop="reject" title="Don't send it; the agent is told, with your reason">Reject</button></div>` : "") +
      (n.to && n.state === "sent" && !n.arrived ? `<div class="rv-row">` + (teamLost(n.id) ? `<span class="rv-meta">${esc(shortName(n.to))} is idle and never answered: its run was lost?</span> ` +
        `<button data-rop="sendagain" class="primary" title="Give ${attr(shortName(n.to))} this request again, unchanged">Send again ▸</button>` : "") + `<button data-rop="withdraw" title="Take it back from ${attr(n.to)} (its copy goes, a queued message with it); both agents are told. Then this agent can ask it again">Withdraw</button></div>` : "") +
      (n.to && g.length && k < g.length && g.some(x => x.arrived && !x.delivered) ? `<div class="rv-row"><span class="rv-meta">${k} of ${g.length} in</span>` +
        `<button data-rop="deliver" title="Give the agent the answers in so far; the rest come one by one">Deliver now</button></div>` : "") +
      (n.from && n.state === "open" ? `<div class="rv-row"><button data-rop="resend" title="Send it to this agent again">Send again</button></div>` : "") + `</div>`;
  }
  function showPair(o, el, rid) {
    const list = noteList.filter(n => isReq(n) && other(n) === o), pop = $("rv-notepop");
    if (!list.length || editing) return;
    clearTimeout(popTimer);
    pop.dataset.nid = "", pop.dataset.pair = o;
    pop.innerHTML = `<div class="rv-meta"><b>This agent ↔ ${agentLink(o, true)}</b> · ${list.length} request${list.length === 1 ? "" : "s"}</div>` +
      list.slice(-5).map(entryHtml).join("");
    const r = el.getBoundingClientRect();
    pop.style.left = Math.max(scrollX + 4, Math.min(r.left + scrollX, scrollX + innerWidth - 330)) + "px";
    pop.style.top = r.bottom + scrollY + 4 + "px";
    pop.style.display = "block";
    const e = rid && pop.querySelector(`[data-rid="${CSS.escape(rid)}"]`);
    if (e) e.scrollIntoView({block: "nearest"});
  }
  const reqApi = body => api("request", body).then(r => {
    if (r.error) alert(r.error);
    if (r.notes) renderNotes(r.notes);
    refresh();
  }).catch(e => alert("The server didn't take it (" + e.message + "): nothing was sent. " +
    "If DirAI wasn't restarted since the requests feature came in, restart it (DirAI stop, then DirAI start)."));
  function reqOp(op, id) {
    const n = noteList.find(x => x.id === id), pop = $("rv-notepop"), at = {left: parseFloat(pop.style.left) || scrollX + 20, top: parseFloat(pop.style.top) || scrollY + 80};
    // seen: the text you read, per request: the server refuses one that changed since (C2)
    const seen = list => Object.fromEntries(list.map(x => [x.id, x.note || ""]));
    if (op === "sendall") {
      const all = noteList.filter(x => x.to && x.state === "draft");
      return reqApi({op: "send", all: true, ids: all.map(x => x.id), seen: seen(all)});
    }
    if (!n) return;
    hidePop();
    if (op === "send") reqApi({op: "send", ids: [id], seen: seen([n])});
    else if (op === "withdraw") confirm(`Withdraw request ${n.n} from ${n.to}? Its copy there goes; both agents are told.`) && reqApi({op: "withdraw", id});
    else if (op === "deliver") reqApi({op: "deliver", group: n.group});
    else if (op === "edit") noteEditor(`Request ${n.n} to ${n.to}`, n.note || "", at, t => t && noteApi({op: "edit", id, note: t}));
    else if (op === "reject") noteEditor(`Reject request ${n.n} to ${n.to}: why? (the agent is told)`, "", at, t => reqApi({op: "reject", id, reason: t}));
    else if (op === "resend") post("comment", {text: "", notes: [id]});
    else if (op === "sendagain") reqApi({op: "resend", id});      // its run on the asked agent was lost (S2)
  }
  document.addEventListener("mouseover", e => {
    const c = e.target.closest && e.target.closest(".rv-rchip");
    if (c) showPair(c.dataset.pair, c);
  });
  document.addEventListener("click", e => {
    const c = e.target.closest && e.target.closest("#rv-requests [data-pair], #rv-requests [data-rop]");
    if (!c) return;
    if (c.dataset.rop) reqOp(c.dataset.rop);
    else showPair(c.dataset.pair, c);
  });
  $("rv-notepop").addEventListener("click", e => {
    const b = e.target.closest("[data-rop]"), row = b && b.closest("[data-rid]");
    if (row) reqOp(b.dataset.rop, row.dataset.rid);
  });
  // --- manager view (improvement/agent-notes M1-M4) ---------------------------------------------------------
  // On a ★ Manager's page: every agent linked to it by requests, hop by hop until no new one (agents.py team()),
  // drawn as columns by hops; a node is an agent with its status, an edge the pair's requests. A click opens what
  // it holds; each button calls the endpoint that agent's own page uses, with agent set to it: your click, the
  // same checks there. The manager agent itself gets no such power.
  let teamView = null, teamAt = 0;
  document.body.insertAdjacentHTML("beforeend", '<div id="rv-teampop"></div>');
  const TCOL = {working: "#b26b00", queued: "#7b1fa2", unread: "#0b63ce", read: "#2e7d32", closed: "#666", none: "#999", asking: "#c62828"};
  const REQ_COL = {draft: "#c62828", sent: "#0b63ce", done: "#2e7d32", open: "#a86b00", rejected: "#999"};
  // the ★ Manager level: 1, 2 or "all" (true, from before levels, is "all")
  function mgrLevel() { const m = state && state.manager; return m === 1 || m === 2 ? m : "all"; }
  const shortName = p => p ? p.split("/").pop() : "top agent";
  const nameLink = p => p ? agentLink(p, true) : "top agent";
  function teamTick(on) {
    if (!on) {
      teamView = null;
      return drawTeam();
    }
    if (Date.now() - teamAt < 15000) return;
    teamAt = Date.now();
    api("team", {op: "view"}).then(r => { teamView = r.team || null; renderRequests(); }).catch(() => {});   // chips depend on it (P1)
  }
  // a node's status, always, as [text, colour] (P2: what waits for you is a second pill, nodeNeeds)
  const nodeSays = n => [(LABEL[n.status] || n.status) + (n.removed ? " · removed" : ""), TCOL[n.status] || "#999"];
  function nodeNeeds(n) {
    const d = n.drafts.length;
    return [n.asks.length || n.denials.length ? "needs you" : "", d ? d + " draft" + (d > 1 ? "s" : "") + " to send" : ""].filter(Boolean).join(" · ");
  }
  // a request of the page's agent the Team view found sent, unanswered, with its agent idle (S2)
  function teamLost(id) { return !!(teamView && teamView.edges.some(e => e.entries.some(x => x.id === id && x.lost))); }
  function drawTeam() {
    let sec = $("rv-team");
    if (!teamView) {
      drawTeam.shown = null;
      return sec && sec.remove();
    }
    if (!sec) {                     // inside the one box (renderRequests), under its title line
      const bar = $("rv-requests");
      if (!bar) return;
      sec = document.createElement("div"), sec.id = "rv-team";
      bar.append(sec);
    }
    const key = JSON.stringify(teamView);
    if (key === drawTeam.shown) return;
    drawTeam.shown = key;
    // Vertical: this agent on top, each hop one centred row below it, however many agents (the box scrolls sideways
    // when it's wider than the page); an edge runs from a box's bottom to the lower box's top, its label just above
    // the lower box; same-row edges curve below
    const W = 170, H = 64, GX = 20, RV = H + 64, LM = 64, cols = {}, pos = {}, hopAt = [];
    teamView.nodes.forEach(n => (cols[n.hops] = cols[n.hops] || []).push(n));
    const hopsList = Object.keys(cols).map(Number).sort((a, b) => a - b);
    const full = Math.max(...Object.values(cols).map(c => c.length)) * (W + GX) - GX;
    let line = 0;
    hopsList.forEach(k => {
      const row = cols[k], y = 10 + line++ * RV, x0 = LM + (full - (row.length * (W + GX) - GX)) / 2;
      row.forEach((n, i) => pos[n.path] = {x: x0 + i * (W + GX), y});
      hopAt.push([k, y]);
    });
    const w = LM + full + LM, h = 10 + (line - 1) * RV + H + 46;   // right margin = the hop labels', so the boxes sit centred
    let svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" font-family="system-ui,sans-serif">` +
      hopAt.map(([k, y]) => `<text x="4" y="${y + H / 2 + 4}" font-size="11" fill="#777" font-style="italic">${k ? k + " hop" + (k > 1 ? "s" : "") : "this agent"}</text>`).join("");
    teamView.edges.forEach((e, i) => {
      const a = pos[e.a], b = pos[e.b];
      if (!a || !b) return;
      const last = e.entries[e.entries.length - 1] || {}, col = REQ_COL[last.state] || "#555";
      const same = a.y === b.y, [p, q] = same ? (a.x <= b.x ? [a, b] : [b, a]) : a.y < b.y ? [a, b] : [b, a];
      const x1 = p.x + W / 2, y1 = p.y + H, x2 = q.x + W / 2, y2 = same ? q.y + H : q.y;
      const d = same ? `M${x1},${y1} C${x1},${y1 + 40} ${x2},${y2 + 40} ${x2},${y2}` : `M${x1},${y1} L${x2},${y2}`;
      const my = same ? y1 + 30 : y2 - 18, mx = same ? (x1 + x2) / 2 : x1 + (x2 - x1) * (my - y1) / (y2 - y1);
      const label = last.n ? `#${last.n} ${last.state === "sent" && last.progress ? "in progress" : REQ_SHORT[last.state] || last.state}` : "";
      svg += `<g class="rv-te" data-tedge="${i}"><title>${esc(shortName(e.a))} ↔ ${esc(shortName(e.b))}: ${e.entries.length} request${e.entries.length === 1 ? "" : "s"}</title>` +
        `<path d="${d}" fill="none" stroke="transparent" stroke-width="12"/>` +
        `<path d="${d}" fill="none" stroke="${col}" stroke-width="1.8"${last.state === "draft" ? ' stroke-dasharray="5 4"' : ""}/>` +
        (label ? `<rect x="${mx - label.length * 3.1 - 5}" y="${my - 9}" width="${label.length * 6.2 + 10}" height="16" rx="8" fill="#fff" stroke="${col}"/>` +
          `<text x="${mx}" y="${my + 3}" font-size="10.5" fill="${col}" text-anchor="middle">${esc(label)}</text>` : "") + `</g>`;
    });
    teamView.nodes.forEach(n => {
      const {x, y} = pos[n.path], [says, col] = nodeSays(n), needs = nodeNeeds(n), name = shortName(n.path);
      const sw = says.length * 6.2 + 12, nx = x + 8;      // what waits for you: a pill on its own line, fit to W
      const nt = needs.length > 24 ? needs.replace(" to send", "") : needs;
      svg += `<g class="rv-tn" data-tnode="${attr(n.path)}" opacity="${n.removed ? 0.45 : 1}"><title>${esc(n.path || "the tree's top agent")}</title>` +
        `<rect class="box" x="${x}" y="${y}" width="${W}" height="${H}" rx="6" fill="#fff" stroke="${needs ? TCOL.asking : col}" stroke-width="${n.hops ? 1.4 : 2.4}"/>` +
        `<text x="${x + 8}" y="${y + 18}" font-size="12" font-weight="600" fill="#222">${n.hops ? "" : "★ "}${esc(name.length > 22 ? name.slice(0, 21) + "…" : name)}</text>` +
        `<rect x="${x + 8}" y="${y + 25}" width="${sw}" height="16" rx="8" fill="${col}"/>` +
        `<text x="${x + 14}" y="${y + 37}" font-size="10.5" fill="#fff">${esc(says)}</text>` +
        (needs ? `<rect x="${nx}" y="${y + 44}" width="${nt.length * 6.2 + 12}" height="16" rx="8" fill="${TCOL.asking}"/>` +
          `<text x="${nx + 6}" y="${y + 56}" font-size="10.5" fill="#fff">${esc(nt)}</text>` : "") + `</g>`;
    });
    const lv = teamView.level || "all", more = teamView.more || 0;
    sec.innerHTML = `<span class="rv-meta">${teamView.nodes.length > 1 ? `${teamView.nodes.length - 1} agent${teamView.nodes.length > 2 ? "s" : ""} linked to this one by requests, ` +
      (lv === "all" ? "followed until no new one" : `up to ${lv} hop${lv === 1 ? "" : "s"} away`) + ". Click an agent or a request to approve, unblock or send."
      : "No agent " + (lv === "all" ? "is linked to this one by requests yet." : `within ${lv} hop${lv === 1 ? "" : "s"}.`)}` +
      (more ? ` <i>+${more} more at ${lv + 1}+ hops: click ★ Manager to reach further.</i>` : "") + `</span><div class="rv-tscroll">` + svg + "</svg></div>";
  }
  function teamPop(html, ev) {
    const pop = $("rv-teampop");
    pop.innerHTML = html;
    pop.style.left = Math.max(scrollX + 4, Math.min(ev.pageX, scrollX + innerWidth - 380)) + "px";
    pop.style.top = ev.pageY + 10 + "px";
    pop.style.display = "block";
  }
  function nodeHtml(n) {
    const me = n.hops === 0, sec = (rest, id) => `<div class="rv-tsec" data-tagent="${attr(n.path)}"${id ? ` data-tid="${attr(id)}"` : ""}>${rest}</div>`;
    let h = `<div><b>${me ? "★ This agent" : nameLink(n.path)}</b> · ${esc(nodeSays(n)[0])}${n.inbox ? " · " + n.inbox + " queued" : ""}</div>`;
    n.asks.forEach(a => h += sec(`<div class="rv-meta">Asks to use:</div><pre>${esc(a.text)}</pre><div class="rv-row">` +
      `<button data-top="answer" data-choice="allow" class="primary">Allow</button>` +
      (a.rules.length ? `<button data-top="answer" data-choice="always" title="Allow it, and keep the rule for that agent">Always allow</button>` : "") +
      `<button data-top="answer" data-choice="deny">Deny</button></div>`, a.id));
    if (n.denials.length) h += sec(`<div class="rv-meta">Refused actions:</div>` + n.denials.map(d =>
      `<pre>${d.blocked ? "always blocked, run it yourself: " : ""}${esc(d.text.slice(0, 300))}${d.count > 1 ? " ×" + d.count : ""}</pre>`).join("") +
      `<div class="rv-row">${n.denials.some(d => !d.blocked) ? `<button data-top="grant" class="primary" title="Grant them for the retry this starts">Allow once</button>` +
        `<button data-top="grant" data-always="1" title="Grant them, and keep them for that agent">Always allow</button>` : ""}<button data-top="dismiss">Dismiss</button></div>`);
    n.drafts.forEach(d => h += sec(`<div class="rv-meta">Request #${d.n} to ${nameLink(d.to)}, a draft:</div>${esc(d.note)}` +
      `<div class="rv-row"><button data-top="send" data-h="${attr(d.h || "")}" class="primary">Send ▸</button><button data-top="reject">Reject</button></div>`, d.id));
    if (!me) h += sec(`<div class="rv-row">` + (n.removed ? `<button data-top="addback">Add back to the team</button>`
      : n.team ? `<button data-top="remove" title="Out of this agent's colleagues; it stays out until you add it back">Remove from team</button>`
      : `<span class="rv-meta">One of your own colleagues, or none: the team doesn't manage it</span>`) + `</div>`);
    return h;
  }
  function edgeHtml(e) {
    return `<div><b>${nameLink(e.a)} ↔ ${nameLink(e.b)}</b> · ${e.entries.length} request${e.entries.length === 1 ? "" : "s"}</div>` + e.entries.map(x =>
      `<div class="rv-tsec" data-tagent="${attr(x.asker)}" data-tid="${attr(x.id)}"><div class="rv-meta">#${x.n} ${esc(shortName(x.asker))} → ` +
      `${esc(shortName(x.to))} · ${esc(x.noanswer ? "no answer" : x.by_agent ? "withdrawn by " + shortName(x.asker) : x.state === "sent" && x.progress ? "in progress: " + x.progress : REQ_SAYS[x.state] || x.state)} · ${esc(x.created || "")}</div>${esc(x.note)}` +
      (x.answer ? `<div class="rv-meta">Answer: ${esc(x.answer)}</div>` : "") + (x.reason ? `<div class="rv-meta">${x.by_agent ? "Its reason" : "Your reason"}: ${esc(x.reason)}</div>` : "") +
      (x.state === "draft" ? `<div class="rv-row"><button data-top="send" data-h="${attr(x.h || "")}" class="primary">Send ▸</button><button data-top="reject">Reject</button></div>` : "") +
      (x.state === "sent" && !x.arrived ? `<div class="rv-row">` + (x.lost ? `<span class="rv-meta">${esc(shortName(x.to))} is idle and never answered: its run was lost?</span> ` +
        `<button data-top="resend" class="primary" title="Give ${attr(shortName(x.to))} this request again, unchanged">Send again ▸</button>` : "") +
        `<button data-top="withdraw" title="Take it back; both agents are told">Withdraw</button></div>` : "") +
      `</div>`).join("");
  }
  document.addEventListener("click", e => {
    const pop = $("rv-teampop"), t = e.target.closest && e.target.closest("#rv-team [data-tnode], #rv-team [data-tedge]");
    if (t && teamView && !e.target.closest("a")) {
      const n = t.dataset.tnode !== undefined ? teamView.nodes.find(x => x.path === t.dataset.tnode) : null;
      const edge = !n && teamView.edges[+t.dataset.tedge], me = teamView.nodes[0].path;   // hops 0
      // P1: an edge of this page's agent opens the pop-up its chip opened (Edit, Deliver now, Send again…)
      if (edge && (edge.a === me || edge.b === me) && noteList.some(x => isReq(x) && other(x) === (edge.a === me ? edge.b : edge.a))) {
        pop.style.display = "none";
        const at = {getBoundingClientRect: () => ({left: e.clientX, bottom: e.clientY})};
        return showPair(edge.a === me ? edge.b : edge.a, at);
      }
      return teamPop(n ? nodeHtml(n) : edgeHtml(edge), e);
    }
    if (pop.style.display === "block" && !pop.contains(e.target)) pop.style.display = "none";
  });
  $("rv-teampop").addEventListener("click", e => {
    const b = e.target.closest("[data-top]"), sec = b && b.closest("[data-tagent]");
    if (!sec) return;
    const agent = sec.dataset.tagent, id = sec.dataset.tid, op = b.dataset.top;
    const node = teamView && teamView.nodes.find(x => x.path === agent);
    let call;
    if (op === "answer") call = api("answer", {agent, id, choice: b.dataset.choice});
    else if (op === "grant") call = api("grant", {agent, always: !!b.dataset.always,
      rules: [...new Set(node.denials.filter(d => !d.blocked).flatMap(d => d.rules))]});
    else if (op === "dismiss") call = api("dismiss", {agent});
    else if (op === "send") call = api("request", {agent, op: "send", ids: [id], seen: b.dataset.h ? {[id]: b.dataset.h} : {}});
    else if (op === "withdraw") {
      if (!confirm("Withdraw this request? Its copy goes; both agents are told.")) return;
      call = api("request", {agent, op: "withdraw", id});
    }
    else if (op === "resend") call = api("request", {agent, op: "resend", id});
    else if (op === "reject") {
      const why = window.prompt("Reject this request: why? (the agent is told)", "");
      if (why === null) return;
      call = api("request", {agent, op: "reject", id, reason: why});
    } else if (op === "remove") call = api("colleague", {remove: agent});      // from this (the manager's) colleagues
    else if (op === "addback") call = api("team", {op: "addback", path: agent});
    else return;
    $("rv-teampop").style.display = "none";
    call.then(r => { if (r && r.error) alert(r.error); teamAt = 0; refresh(); })
      .catch(err => alert("The server didn't take it (" + err.message + "): nothing changed."));
  });
  document.addEventListener("click", e => {
    if (!(e.target.closest && e.target.closest("#rv-mgr"))) return;
    // each click reaches one hop further: ☆ → ★ · 1 → ★ · 2 → ★ · all → ☆ (off, after a confirm)
    const lvl = state && state.manager ? mgrLevel() : 0, next = {0: 1, 1: 2, 2: "all"}[lvl];
    if (!next && !confirm("Turn Manager off? The team leaves this agent's colleagues (your own colleagues stay).")) return;
    api("team", next ? {op: "on", level: next} : {op: "off"}).then(r => {
      if (r.error) alert(r.error);
      teamView = r.team || null, teamAt = Date.now();
      drawTeam();
      refresh();
    }).catch(err => alert("The server didn't take it (" + err.message + "). If DirAI wasn't restarted since this came in, restart it."));
  });

  // a reply of a run that drafted requests: "Request to B drafted ▸", which opens it in the Requests bar
  const requestLinksHtml = list => `<div class="rv-npoint">${list.map(r => `Request to ${agentLink(r.to, true)} <a class="rv-rlink" href="#" data-rpair="${attr(r.to)}" data-rid="${attr(r.id)}" ` +
    `title="Read it, then send, edit or reject it">drafted ▸</a>`).join(" · ")}</div>`;
  // answers to this agent's requests (agents.py _deliver): one line per answering agent, which opens its note
  // in the Requests bar; the full text the agent got stays folded below (C3, improvement/agent-notes)
  // answers: [{to, n}] the server stored on the message (F6); older messages: found in the text
  function answersHtml(text, answers) {
    const by = {};
    if (answers && answers.length) answers.forEach(a => (by[a.to] = by[a.to] || []).push(String(a.n)));
    else for (const [, n, to] of text.matchAll(/^Request (\d+) to ([^\s:]+):/gm)) (by[to] = by[to] || []).push(n);
    const links = Object.keys(by).map(to => {
      const ns = by[to], x = noteList.find(y => y.to === to && String(y.n) === ns[ns.length - 1]);
      return `Answers from ${agentLink(to, true)} to request${ns.length > 1 ? "s" : ""} ${ns.join(", ")} ` +
        `<a class="rv-rlink" href="#" data-rpair="${attr(to)}" data-rid="${attr(x ? x.id : "")}" title="Open the note in the Requests bar">▸</a>`;
    });
    return (links.length ? `<div class="rv-npoint">${links.join(" · ")}</div>` : "") +
      `<details class="rv-sel"><summary>The full message the agent got</summary><div class="rv-quote">${esc(text)}</div></details>`;
  }
  $("rv-thread").addEventListener("click", e => {
    const a = e.target.closest(".rv-rlink");
    if (!a) return;
    e.preventDefault();
    const chip = document.querySelector(`#rv-requests [data-pair="${CSS.escape(a.dataset.rpair)}"]`) ||   // on a manager: the agent's node (P1)
      document.querySelector(`#rv-team [data-tnode="${CSS.escape(a.dataset.rpair)}"]`);
    if (!chip) return a.classList.add("rv-broken"), a.title = "This request is gone";
    go(chip);
    setTimeout(() => showPair(a.dataset.rpair, chip, a.dataset.rid), 400);
  });
  // the box takes a link (as before) or a keyword: matching agents of this tree are listed to pick from
  const isLink = s => /^(https?:|[\/~.])/.test(s) || /index\.html?$/i.test(s);
  let collSeq = 0;
  function collSearch() {
    const v = $("rv-colllink").value.trim(), n = ++collSeq;
    if (!v || isLink(v)) { $("rv-collres").innerHTML = ""; return; }
    fetch("/_review/colleague_search?agent=" + encodeURIComponent(AGENT) + "&q=" + encodeURIComponent(v))
      .then(r => r.json()).catch(() => ({results: []})).then(r => {
        if (n !== collSeq) return;      // a newer keystroke is already searching
        const res = r.results || [];    // 4 rows show; the rest scroll (#rv-collres max-height)
        $("rv-collres").title = res.length > 4 ? res.length + " matches; scroll for more" : "";
        $("rv-collres").innerHTML = res.length ? res.map(c =>
          `<div class="rv-hit"><span class="rv-hitx" title="${attr(c.path + " " + c.title + " (" + c.why + ")")}">` +
          `<b>${esc(c.path || "top agent")}</b> ${esc(c.title)} <i>${esc(c.why)}</i></span>` +
          (c.added ? `<i>already a colleague</i>` : `<button data-add="${attr(c.path || "/")}">+ Add</button>`) + "</div>").join("")
          : "<div>No agent matches.</div>";
      });
  }
  $("rv-colladd").onclick = () => {
    const add = $("rv-colllink").value.trim();
    if (!add) return;
    if (!isLink(add)) return collSearch();
    api("colleague", {add}).then(r => { if (r.error) alert(r.error); else $("rv-colllink").value = ""; refresh(); });
  };
  $("rv-colllink").oninput = collSearch;
  $("rv-colllink").onkeydown = e => { if (e.key === "Enter") $("rv-colladd").click(); };
  $("rv-collres").addEventListener("click", e => {
    const b = e.target.closest("[data-add]");
    if (b) api("colleague", {add: b.dataset.add}).then(r => {
      if (r.error) alert(r.error); else { $("rv-colllink").value = ""; $("rv-collres").innerHTML = ""; }
      refresh();
    });
  });
  $("rv-colllist").addEventListener("click", e => {
    const b = e.target.closest("[data-coll]"), m = e.target.closest("[data-mode]");
    if (b) post("colleague", {remove: b.dataset.coll});
    if (m && (m.dataset.next !== "all" || confirm(`Let this agent edit everything in ${m.dataset.mode || "the tree's top agent"}? ` +
        "That includes the folders of every agent inside it, even while they run.")))
      post("colleague", {mode: m.dataset.mode, value: m.dataset.next});
  });
  $("rv-once").onclick = () => grant(false);
  $("rv-always").onclick = () => grant(true);
  $("rv-dismiss").onclick = () => post("dismiss", {});
  try {
    if (sessionStorage.getItem("rv-open")) {
      const t = sessionStorage.getItem("rv-top");
      if (t !== null) keepTop = +t;
      sessionStorage.removeItem("rv-open"); sessionStorage.removeItem("rv-top");
      $("rv-btn").click();
    }
  } catch (e) {}
  refresh();

  // A favorite star before the page's title: the same favorites.json as the agent list's stars.
  (function () {
    const h = document.querySelector("h1") || document.querySelector("#dirai-card > summary");
    if (!h) return;
    const s = document.createElement("button");
    s.id = "rv-pagestar";
    s.style.cssText = "border:0;background:none;padding:0 6px 0 0;font-size:inherit;line-height:1;cursor:pointer;color:#999";
    const draw = on => {
      s.dataset.on = on ? "1" : "";
      s.style.color = on ? "#e0a800" : "#999";
      s.textContent = on ? "★" : "☆";
      s.title = on ? "Remove from favorites" : "Add to favorites";
    };
    s.onclick = e => {
      e.preventDefault(); e.stopPropagation();
      const on = !s.dataset.on;
      draw(on);
      api("favorite", {on}).then(res => { if (res.favorites) draw(res.favorites.includes(AGENT)); }).catch(() => draw(!on));
    };
    draw(false);
    h.prepend(s);
    api("favorites").then(f => draw(Array.isArray(f) && f.includes(AGENT))).catch(() => {});
  })();

  // Proposal 80: a link to another agent of this tree is drawn as a button in that agent's status colour
  // (the agent list's: unread blue, read green, working amber, queued purple, needs you red, TaskDone grey).
  // It stays the same <a href> (click, middle-click and copy link work); only classes and a title are set,
  // so the page's text (notes, change highlights, selections) is untouched. Statuses: /_review/all, every
  // 30 s while the tab is visible. Links to anything else (anchors, files, outside, other trees) are left alone.
  (function () {
    const STATUS = ["unread", "read", "working", "queued", "closed", "asking", "none"];
    const NAME = {closed: "TaskDone", asking: "needs you"};
    const style = document.createElement("style");
    style.textContent = "a.rv-linkbtn{color:#fff!important;padding:0 7px;border-radius:9px;text-decoration:none!important;" +
      "font-weight:600;white-space:nowrap}a.rv-linkbtn:hover{outline:2px solid #0004}a.rv-linkbtn.rv-closed{opacity:.75}";
    document.head.appendChild(style);
    // the tree's root URL path: this page's path without its agent folder. Runs of "/" count as one, as
    // the server serves them (a URL typed as a//b keeps its empty segment through relative links)
    const oneSlash = s => s.replace(/\/{2,}/g, "/");
    const here = oneSlash(decodeURI(location.pathname)).replace(/index\.html$/, "").replace(/\/?$/, "/");
    const root = AGENT ? here.slice(0, here.length - AGENT.length - 1) : here;
    function agentOfLink(a) {
      const href = a.getAttribute("href");
      if (!href || href.startsWith("#") || a.closest("[id^=rv-],[id^=na-]")) return null;
      let u;
      try { u = new URL(href, location.href); } catch (e) { return null; }
      if (u.origin !== location.origin) return null;
      let p;
      try { p = oneSlash(decodeURI(u.pathname)); } catch (e) { return null; }
      if (!p.startsWith(root) || !/(\/|\/index\.html)$/.test(p) && /\.[^/]*$/.test(p)) return null;
      return p.slice(root.length).replace(/(^|\/)index\.html$/, "").replace(/\/$/, "");
    }
    let all = null;
    function paint() {
      if (!all) return;
      document.querySelectorAll("a[href]").forEach(a => {
        const ag = agentOfLink(a), s = ag !== null && ag !== AGENT && all[ag];
        a.classList.remove("rv-linkbtn", ...STATUS.map(k => "rv-" + k));
        if (a.dataset.rvTitle !== undefined) {   // our title goes; a title the page gave the link comes back
          if (a.dataset.rvTitle) a.title = a.dataset.rvTitle; else a.removeAttribute("title");
          delete a.dataset.rvTitle;
        }
        if (!s) return;
        const st = s.asking || s.denied ? "asking" : s.status;
        a.classList.add("rv-linkbtn", "rv-" + st);
        a.dataset.rvTitle = a.getAttribute("title") || "";
        a.title = [(ag || "(top)") + ": " + (NAME[st] || st), s.updated && "last reply " + s.updated,
          s.inbox && s.inbox + " queued", s.denied && s.denied + " refused action" + (s.denied === 1 ? "" : "s"),
          a.dataset.rvTitle].filter(Boolean).join(" · ");
      });
    }
    function poll() {
      if (document.hidden) return;
      fetch("/_review/all").then(r => r.ok ? r.json() : null).then(d => { if (d) { all = d; paint(); } }).catch(() => {});
    }
    poll();
    setInterval(poll, 30000);
    document.addEventListener("visibilitychange", poll);
    // the page swaps its content in place after a run (updatePage): draw the new links too
    let again = null;
    new MutationObserver(() => { clearTimeout(again); again = setTimeout(paint, 300); })
      .observe(document.body, {childList: true});
  })();
})();
