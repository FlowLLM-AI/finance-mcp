# Finance Studio

只保留在线预测、晚间预测对比、离线回测。页面从两套研究服务读取已发布的目录和结果。AxonX 只出现在离线页。Axon2 三页共用批次、时点、日期、股票池、EMA 和 TopN，可复制当前 URL。没有对应日期的结果时显示缺失。

## 本地运行

使用 Node.js 22.13+，先启动 AxonX 和 Axon2。默认分别连接 127.0.0.1 的 8081、8082 端口。只启用一个来源时，启动前设置 `VITE_SOURCES=axonx` 或 `VITE_SOURCES=axon2`。

```sh
npm ci
npm test
npm run build
npm run dev -- --host 127.0.0.1
```

研究服务启用鉴权时，分别在服务端配置只读角色。以下是 Axon2 的 YAML 片段，AxonX 删除 `online_result` 和 `comparison_result` 即可。

```yaml
access:
  tokens:
    STUDIO_READER: reader
  roles:
    reader:
      jobs:
        result_catalog: {}
        online_result: {}
        comparison_result: {}
        backtest_result: {}
```

在每个服务的环境中单独设置其 `STUDIO_READER`，启动开发代理时把对应的值分别传入 `AXONX_READ_TOKEN` 和 `AXON2_READ_TOKEN`。不要把密钥写入前端或 `VITE_*` 变量。生产环境将 `dist/` 放在受访问控制的站点，由反向代理仅转发 `POST /api/{axonx,axon2}/<只读任务名>`，去掉服务前缀并在服务端加只读凭据。代理规则见 `vite.config.js`。禁止代理研究提交、任务管理、文件读取和行情下载。
