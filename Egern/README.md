# Egern 远程分流

日常只编辑 [Modules/Custom.yaml](Modules/Custom.yaml)。主配置只引用 [Modules/Routing.yaml](Modules/Routing.yaml)。仓库公开，请勿提交任何节点、密钥、凭据、订阅地址或完整客户端配置。

## 快速定位

| 想做什么 | 打开哪里 | 如何维护 |
|---|---|---|
| 新增、删除或临时停用分流 | [Custom.yaml](Modules/Custom.yaml) 中搜索「新增规则写在这里」 | 手动编辑，按顺序首条命中 |
| 调整已有分流 | 同一文件的 02.01 至 02.05 | 依次为 Pay、General、AI 产品、第三方服务和 AI 网段 |
| 让域名返回真实 IP | 同一文件的 01 区 | 只影响 Fake IP，不指定流量出口 |
| 调整公共规则的顺序和出口 | [Order.yaml](Sources/Order.yaml) | 只在需要调整整组时修改 |
| 核对客户端实际加载的内容 | [Routing.yaml](Modules/Routing.yaml) | 自动生成，不直接编辑 |
| 查看公共 IPv4 与 IPv6 网段 | [五份 IP 库](Rules/) | 自动同步，策略由 Order.yaml 指定 |
| 查看自动维护机制 | [构建脚本](../scripts/build_egern.rb) 和 [工作流](../.github/workflows/build-egern.yml) | 仅在改变构建逻辑或更新周期时修改 |

注释中的示例默认不生效。停用多行规则时，请同时注释规则类型、匹配值、策略名和附加字段。只改注释时，任务可以成功运行而不产生新的分流提交。

## 在 Egern 中使用

保留原来的 DNS、节点、策略组、两条 DoH 地址出口及 General 兜底。删除已经迁入模块的本地真实 IP 列表和分流规则，避免重复。把下列模块放在主配置最后。已有其他模块时合并到同一列表。

```yaml
modules:
  - name: "Egern Routing"
    url: "https://raw.githubusercontent.com/miaoshououdezhi/Proxy/main/Egern/Modules/Routing.yaml"
    enabled: true
    update_interval: 3600
```

首次使用时先保留原配置，手动更新模块及其引用的规则集，确认下载完成。远程资源未就绪时，未匹配的请求可能走 General。若下载失败，先检查 raw.githubusercontent.com 的可达性。不要同时导入 Custom.yaml。

## 自定义规则

- `real_ip_domains` 仅指定哪些域名使用真实 IP。通配符要加引号，根域名和子域名分别维护。
- `rules` 依次匹配，首条命中生效。`domain` 精确匹配，`domain_suffix` 包含子域名。网段分为 `ip_cidr` 和 `ip_cidr6`，并保留 `no_resolve: true`。
- 策略名区分大小写。可用 General、WI-FI、Mobile、AI、Pay、Social、Stream、Games、Apple、DIRECT 和 REJECT。
- 将下面示例中的列表项加入已有的 `rules` 下，只保留一个 `rules` 键。删除时移除整个列表项。需要清空某一栏时写成 `rules: []` 或 `real_ip_domains: []`。

```yaml
  - domain_suffix:
      match: "example.org"
      policy: "AI"
  - ip_cidr6:
      match: "2001:db8::/32"
      policy: "General"
      no_resolve: true
```

## 匹配顺序与更新

[Sources/Order.yaml](Sources/Order.yaml) 把公共规则分成两段，中间插入个人规则。先处理 DoH 入口、广告、内网和国内银行，再处理个人规则、服务域名、服务网段和区域分流。与广告集合重叠的个人规则仍可能先被拦截。DoH 两项在本地和模块开头保持相同出口，避免依赖合并先后。默认出口仅在本地设置。

- 编辑 Custom.yaml 或 Order.yaml 后，[构建任务](https://github.com/miaoshououdezhi/Proxy/actions/workflows/build-egern.yml) 校验规则，生成 Routing.yaml。等待任务通过，再在 Egern 中刷新。模块检查周期为一小时，已有外部域名集沿用各自的更新间隔。
- 每天北京时间 04:37 计划从 [MetaCubeX](https://github.com/MetaCubeX/meta-rules-dat/tree/meta/geo/geoip) 同一版本刷新五份双栈 LIST。也可在 Actions 中手动运行。客户端每 24 小时检查一次这五个文件。
- 首次发布保留原配置网段。更新时校验双栈、CIDR、重复项和条目数量。如有错误则构建失败，不提交本次生成结果。手动修正源文件后重新运行。不要在线直接修改生成文件。
- [Rules](Rules/) 中的五个 IP 规则集是从上游公开 LIST 转换的 Egern YAML。上游许可见 [LICENSE](Rules/LICENSE)。其余远程域名规则保留原地址。

## 本地验证

使用 Ruby 3.1 或更高版本，在仓库根目录运行，无需安装第三方库。

```sh
ruby scripts/build_egern.rb
```

需要连同 IP 库更新时，准备一个含有 private.list、telegram.list、netflix.list、google.list、cn.list 的目录，再执行 `ruby scripts/build_egern.rb --lists 目录路径`。提交前检查差异。
