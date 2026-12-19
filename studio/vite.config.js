import { defineConfig } from "vite";
const proxy = {};
for (const [source, port] of Object.entries({ axonx: 8081, axon2: 8082 })) {
  const token = process.env[source.toUpperCase() + "_READ_TOKEN"];
  const prefix = "/api/" + source;
  proxy[
    "^" +
      prefix +
      "/(result_catalog|online_result|comparison_result|backtest_result)$"
  ] = {
    headers: token ? { Authorization: "Bearer " + token } : {},
    target: "http://127.0.0.1:" + port,
    rewrite: (path) => path.slice(prefix.length),
  };
}
export default defineConfig({ server: { proxy }, preview: { proxy } });
