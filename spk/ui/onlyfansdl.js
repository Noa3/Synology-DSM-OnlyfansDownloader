/* DSM desktop window. The jobs run in the package service, so closing this
 * window never stops a download. */
(function () {
  "use strict";
  var BASE = "/webman/3rdparty/OnlyFansDL/app/";
  var TEXTS = {
    ger: {
      connecting: "Verbindung zum Dienst wird hergestellt …",
      offline: "Der Dienst antwortet nicht. Läuft das Paket? Bitte im Paket-Zentrum starten. "
        + "Dieses Fenster verbindet sich danach von selbst."
    },
    enu: {
      connecting: "Connecting to the service …",
      offline: "The service is not responding. Is the package running? Start it in Package Center; "
        + "this window reconnects by itself."
    }
  };
  var lang = "enu";
  try { lang = _S("lang") || lang; } catch (ignore) { /* Use English. */ }
  var text = TEXTS[lang] || TEXTS.enu;

  Ext.define("SYNO.SDS.OnlyFansDL.Instance", {
    extend: "SYNO.SDS.AppInstance",
    appWindowName: "SYNO.SDS.OnlyFansDL.Main",
    constructor: function () {
      this.callParent(arguments);
    }
  });

  Ext.define("SYNO.SDS.OnlyFansDL.Main", {
    extend: "SYNO.SDS.AppWindow",
    constructor: function (cfg) {
      var id = Ext.id(null, "ofdl-window-");
      var timer = null;
      var closed = false;
      var failures = 0;

      this.callParent([Ext.apply({
        title: "OnlyFans DL",
        width: 1120,
        height: 720,
        minWidth: 720,
        minHeight: 480,
        showHelp: false,
        layout: "fit",
        items: [new Ext.BoxComponent({
          height: "100%",
          html: '<div style="position:relative;width:100%;height:100%;background:#f5f7fa">'
            + '<p id="' + id + '-state" role="status" style="position:absolute;left:0;right:0;top:40%;'
            + 'margin:0 auto;max-width:440px;text-align:center;font-size:14px;line-height:1.6;'
            + 'white-space:normal;color:#505a64">' + text.connecting + "</p>"
            + '<iframe id="' + id + '-frame" title="OnlyFans DL" '
            + 'style="display:none;border:0;width:100%;height:100%"></iframe></div>'
        })]
      }, cfg)]);

      // The route exists only while the package runs, so ask before showing it.
      function connect() {
        fetch(BASE + "api/health", { credentials: "same-origin", cache: "no-store" })
          .then(function (response) { return response.json(); })
          .then(function (health) {
            if (!health.ok) throw new Error("not ready");
            if (closed) return;
            var frame = document.getElementById(id + "-frame");
            if (!frame) throw new Error("not rendered");
            frame.src = BASE;
            frame.style.display = "block";
            document.getElementById(id + "-state").style.display = "none";
          })
          .catch(function () {
            if (closed) return;
            failures += 1;
            var state = document.getElementById(id + "-state");
            if (state && failures > 1) state.textContent = text.offline;
            timer = setTimeout(connect, 3000);
          });
      }
      this.on("destroy", function () { closed = true; clearTimeout(timer); });
      connect();
    }
  });
}());
