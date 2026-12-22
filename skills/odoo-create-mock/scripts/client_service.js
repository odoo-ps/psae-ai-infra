// Loaded AFTER Odoo's own code: hands its action service to client.js.
odoo.define("mock.driver", ["@web/core/registry"], (require) => {
    const { registry } = require("@web/core/registry");
    registry.category("services").add("mock_driver", { dependencies: ["action", "dialog", "menu"], start(env, { action, dialog, menu }) {
        env.bus.addEventListener("WEB_CLIENT_READY", () => setTimeout(() => window.MOCK_READY({ action, dialog, menu }), 50));
    } });
});
