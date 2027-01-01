#!/usr/bin/env python3
"""Build the two AliDNS plugins and optional Cloudflare exceptions for Loon."""
from __future__ import annotations

import argparse
import re
import subprocess
import tarfile
import tempfile
import zipfile
from functools import lru_cache
from pathlib import Path

LITE = "China-AliDNS.lpx"
COMPACT = "China-DNS-Compact.lpx"
GLOBAL = "DNS-Exception.lpx"
ALI = "https://dns.alidns.com/dns-query"
CF = "https://cloudflare-dns.com/dns-query"
SUFFIX = ("cn", "xn--fiqs8s", "xn--fiqz9s")
SOURCES = {
    "cn.txt": "https://raw.githubusercontent.com/felixonmars/dnsmasq-china-list/master/accelerated-domains.china.conf",
    "dlc.tar.gz": "https://codeload.github.com/v2fly/domain-list-community/tar.gz/refs/heads/master",
    "top.zip": "https://tranco-list.eu/top-1m.csv.zip",
    "app.zip": "https://s3-us-west-1.amazonaws.com/umbrella-static/top-1m.csv.zip",
}
# Domain count range, byte limit, maximum fraction of roots added or removed.
LIMITS = {LITE: (320, 480, 65_536, .12), COMPACT: (2000, 4200, 500_000, .25),
          GLOBAL: (55, 180, 32_768, .45)}
REQUIRED = set("qq.com baidu.com jd.com taobao.com bilibili.com douyin.com xiaohongshu.com alipay.com".split())
LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
ROOT = re.compile(rf"{LABEL}\.[a-z]{{2,24}}")
# Only two-label service domains, never bare TLDs or shared second-level suffixes.
SHARED = set("""com.hk net.hk org.hk co.uk org.uk co.jp co.kr com.tw com.au co.nz
com.sg com.cn cn.com uk.com co.in co.id co.th com.br com.tr co.za""".split())
SKIP = set("""alidns.com cloudflare-dns.com cloudflare.com cloudflarecn.net cloudflare-cn.com
dns.pub dot.pub doh.pub onedns.net huaweisafedns.com home.arpa local.test
apple.com icloud.com microsoft.com amazonaws.com amazon.com bing.com office.com
office.net windowsupdate.com akamai.net tiktok.com tiktokcdn.com tiktokrow-cdn.com
aliexpress.com aliexpress-media.com lazada.com larksuite.com larksuiteimg-boe.com
larksuiteimg-pre.com larkoffice.com larkofficecdn.com larkofficeimg.com
bydglobal.com vivoglobal.com unionpayintl.com sf-international.com z.ai
webnovel.com alibabacloud.com hoyoverse.com umeng.com umengcloud.com mmstat.com
ali-api-test.net bdns-api-test.net byte-test.com bytedancehermestest.com
byteplus-api-test.com volcdns-test.com volcdns-test.net volcengine-api-test.com""".split())
BAD_TAGS = {"@ads", "@tracking", "@telemetry", "@ad", "@analytics"}
BRANDS = """alibaba amap baidu bilibili bytedance ctrip didi dingtalk douban douyin eleme
feishu huawei iqiyi jd kuaishou meituan netease pinduoduo sina tencent xiaohongshu
xiaomi ximalaya youku zhihu""".split()
APP = re.compile(r"cdn|static|img|pay|api|video|live|wechat|wx|weixin|douyin|bili|qqmusic|weibo|miui|"
                 r"xiaomi|xhs|baidu|xiaohongshu|kuaishou|alipay|amap|taobao|meituan|didi|dianping|"
                 r"netease|feishu|bytedance|youku|dingtalk|game|music|reader|miniapp|weiyun")
SERVICES = """openai anthropic perplexity github gitlab netflix discord telegram reddit
twitter spotify xai huggingface docker python youtube""".split()
# Refresh application and CDN endpoints only, avoiding unrelated branded sites.
INTL = re.compile(r"^(?:chatgpt|claude(?:mcpclient|mcpcontent)?|sora|perplexity|ghcr|githubapp|"
                  r"githubstatus|gitlab-static|nflx(?:ext|img|so)|discord(?:cdn|media|status)|"
                  r"telegram-cdn|reddit(?:media|uploads)|spotifycdn|dockerstatic|pypi|twimg|ytimg)"
                  r"\.(?:com|net|io|ai|co|app|org|media)$")

BASE = set("""
10010.com 115.com 115cdn.com 12306.com 126.com 126.net 127.net 163.com 163jiasu.com 163mail.com
163yun.com 1688.com 17173.com 178.com 188.com 21cn.com 360.com 360buyimg.com 360doc.com
360safe.com 36kr.com 36krcdn.com 37.com 4399.com 4399.net 51job.com 58.com 95516.com abchina.com
acgvideo.com aliapp.org alibaba.com alibabagroup.com alicdn.com alipan.com alipay.com
alipaydev.com alipaydns.com alipayobjects.com alitrip.com aliyun-inc.com aliyun.com
aliyuncdn.com aliyuncs.com aliyundrive.com aliyunpds.com amap.com anjuke.com antfin.com
antgroup.com autonavi.com b23.tv baidu.com baidubce.com baiducontent.com baidupcs.com
baidustatic.com baifubao.com bankcomm.com bcebos.com bdimg.com bdstatic.com bdydns.com
biliapi.com biliapi.net bilibili.com bilicdn1.com biligame.com biliimg.com bilivideo.com
bootcdn.net bytedance.com bytedns.net bytednsdoc.com bytegoofy.com byteimg.com bytescm.com
bytetos.com cainiao-inc.com cainiao.com cainiaoyizhan.com ccb.com cctv.com cctvpic.com cdn20.com
china.com chinacache.com chinahr.com chinanetcenter.com chinaz.com cmbchina.com cnblogs.com
coding.net coolapk.com coolapkmarket.com csdn.net ctrip.com dangdang.com dewu.com dianping.com
didichuxing.com didistatic.com dingding.xin dingtalk.com douban.com doubanio.com doubao.com
douyin.com douyincdn.com douyinec.com douyinpic.com douyinstatic.com douyinvod.com douyu.com
douyu.tv dpfile.com duokan.com duowan.com eastmoney.com ele.me eleme.io etao.com ezviz.com
fanqienovel.com feishu.net feishucdn.com fliggy.com ganji.com gifshow.com gitee.com gitee.io
goofish.com gtimg.com haier.com hao123.com haosou.com hdslb.com hexun.com heytap.com hicloud.com
hihonor.com hikvision.com honor.com honorofkings.com huawei.com huaweicloud.com huazhu.com
hunantv.com huxiu.com huya.com iciba.com icourse163.org iesdouyin.com ifeng.com ifengimg.com
iqiyi.com iqiyipic.com ithome.com ithome.net ixigua.com ixiguavideo.com jcloud.com jd.com jd.hk
jdcdn.com jdcloud.com jdpay.com jdwl.com jianshu.com jianshu.io jianying.com jingdong.com
juejin.im kaoyan.com ke.com kgimg.com kingsoft.com koubei.com ks-cdn.com ksapisrv.com ksord.com
kuaidi100.com kuaishou.com kugou.com lagou.com lanzou.com lanzoub.com lanzoue.com lanzoui.com
lanzouj.com lanzout.com lanzouw.com lanzoux.com le.com leetcode-cn.com lenovomm.com letv.com
lianjia.com liepin.com lizhi.fm lofter.com ly.com maoyan.com meituan.com meituan.net meizu.com
mgtv.com mi-fds.com mi-idc.com mi-img.com mi.com midea.com mihoyo.com mijia.tech miot-spec.org
mipay.com miui.com miwifi.com miyoushe.com msstatic.com myhuaweicloud.com myqcloud.com
myzaker.com netease.com netease.im npmmirror.com oneplus.com oppo.com oppomobile.com oray.com
oray.net oschina.net pddpic.com pinduoduo.com pinduoduo.net pingan.com poizon.com pptv.com
psbc.com qbox.me qcloud.com qcloudcdn.com qcloudimg.com qhimg.com qhimgs.com qidian.com
qingting.fm qiniu.com qiniucdn.com qiyi.com qiyipic.com qq.com qqmail.com qqmusic.com qqurl.com
qunar.com qunarzz.com quqi.com qy.net readnovel.com sandai.net sankuai.com segmentfault.com
sf-express.com sina.com smzdm.com snssdk.com so.com sogo.com sogou.com sogoucdn.com sohu.com
soso.com staticfile.org suning.com taobao.com taobao.net taopiaopiao.com tencent-cloud.net
tencent.com tencentcloudapi.com tencentcs.com tencentmusic.com tenpay.com tmall.com tmall.hk
toutiao.com toutiaoapi.com toutiaocdn.com toutiaoimg.com tudou.com tuniu.com tuya.com tuyacn.com
txlivecdn.com ucweb.com unionpay.com upaiyun.com upyun.com vip.com vipshop.com vipstatic.com
vivo.com volcengine.com volcengineapi.com volces.com vurl.link wangsu.com wanmei.com wechat.com
wegame.com weibo.com weibocdn.com weixin.com weiyun.com xhscdn.com xhslink.com xianyu.com
xiaohongshu.com xiaojukeji.com xiaomi.com xiaomi.net xiaomiev.com xiaomiyoupin.com
xiaoyuansouti.com ximalaya.com xinhuanet.com xmcdn.com xueqiu.com xuetangx.com xunlei.com
yangkeduo.com yeah.net ykimg.com youdao.com youku.com youzan.com youzanyun.com yuanshen.com
yuewen.com yundaex.com yuque.com yximgs.com yy.com yystatic.com zaker.com zdmimg.com zhihu.com
zhihuishu.com zhimg.com zhipin.com zto.com zuoyebang.com
""".split())

EXTRA = set("""
10000.com 10086.com 123865.com 123pan.com 163img.com 17k.com 17track.net 1905.com 3dmgame.com
95588.com aliyuncsslb.com autohome.com baishan-cloud.net baixing.com caixin.com chinamobile.com
cnki.net csslcloud.net deepseek.com didiglobal.com fang.com feizhu.com gamersky.com
heytapmobi.com hupu.com ifanr.com jdcloudcdn.com jdcloudstatic.com jiemian.com kaola.com
kimi.com kuaikanmanhua.com lanhuapp.com manmanbuy.com moonshot.ai qcc.com qdaily.com qianwen.com
qwenlm.ai qxwz.com sh-tencentclb.com shifen.com sspai.com tencentyun.com tianyancha.com
wallstreetcn.com wechatpay.com weixinbridge.com weixinhost.com wetest.net wpscdn.com wpsdns.com
wtxcdn.com xcar.com xiaoyuzhoufm.com xincache.com yealink.com yiche.com zhaopin.com
""".split())

INTERNATIONAL = set("""
alibabacloud.com anthropic.com cdninstagram.com chatgpt.com claude.ai claude.com
claudeusercontent.com discord.com discord.gg discordapp.com discordapp.net docker.com docker.io
facebook.com fbcdn.net ggpht.com github.com github.dev github.io githubassets.com
githubcopilot.com githubusercontent.com gitlab.com google.com googleapis.com googleapis.dev
googleusercontent.com googlevideo.com grok.com gstatic.com hf.co huggingface.co instagram.com
mistral.ai netflix.com nflximg.net nflxvideo.net npmjs.com npmjs.org oaistatic.com
oaiusercontent.com openai.com perplexity.ai pplx.ai pypi.org pythonhosted.org redd.it reddit.com
redditstatic.com scdn.co spotify.com t.me telegram-cdn.org telegram.me telegram.org twimg.com
twitter.com webnovel.com wikimedia.org wikipedia.org x.ai x.com youtu.be youtube-nocookie.com
youtube.com ytimg.com
""".split())

V2_LICENSE = """
MIT License

Copyright (c) 2018-2019 V2Ray

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def download(folder):
    for name, url in SOURCES.items():
        subprocess.run(["curl", "-fsSL", "--proto", "=https", "--retry", "3",
                        "--retry-all-errors", "--connect-timeout", "15", "--max-time", "100",
                        "--max-filesize", "30000000", "-o", str(folder / name), url], check=True)


def domestic(path):
    result = set()
    for row in path.read_text(encoding="utf-8").splitlines():
        if not row.strip() or row.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"server=/([^/]+)/[^/]+", row.strip())
        require(match, "Malformed domestic input")
        result.add(match[1].lower().rstrip("."))
    require(len(result) >= 100_000 and REQUIRED <= result, "Incomplete domestic input")
    return result


def categories(archive):
    # Read text only. Never extract paths, links or executable files from the archive.
    data = {}
    total = 0
    with tarfile.open(archive, "r|gz") as tar:
        for item in tar:
            if not item.isfile() or not re.fullmatch(r"[^/]+/data/[^/]+", item.name):
                continue
            total += item.size
            require(total < 25_000_000 and item.size < 4_000_000, "Oversized category data")
            data[item.name.split("/")[-1]] = tar.extractfile(item).read().decode("utf-8")

    @lru_cache(None)
    def load(name):
        result = set()
        for raw in data.get(name, "").splitlines():
            parts = raw.partition("#")[0].lower().split()
            if not parts:
                continue
            key, tags = parts[0], parts[1:]
            if key.startswith("include:"):
                if key in {"include:category-httpdns-cn", "include:category-ntp-cn"}:
                    continue
                for domain, attrs in load(key[8:]):
                    if all((t.replace("@-", "@") not in attrs if t.startswith("@-")
                            else t in attrs) for t in tags):
                        result.add((domain, attrs))
            else:
                domain = key.removeprefix("domain:")
                if ROOT.fullmatch(domain):
                    result.add((domain, frozenset(tags)))
            require(len(result) < 100_000, "Category expansion too large")
        return result

    home = load("geolocation-cn")
    away = load("geolocation-!cn")
    cn = {d for d, t in home if "@!cn" not in t}
    intl = {d for d, t in away if "@cn" not in t}
    require(len(cn) > 4500 and len(intl) > 8000, "Incomplete classification")
    ads = {d for d, t in home | away if t & BAD_TAGS}
    ads.update(d for d, _ in load("category-ads-all"))
    ads.update(d for d, t in home if "@!cn" in t)
    apps = {d for brand in BRANDS for d, t in load(brand)
            if "@!cn" not in t and not t & BAD_TAGS and APP.search(d)}
    services = {d for name in SERVICES for d, t in load(name)
                if "@cn" not in t and not t & BAD_TAGS and INTL.search(d)}
    return cn, intl, ads, apps, services


def ranking(path, candidates):
    matched = set()
    with zipfile.ZipFile(path) as z:
        info = z.getinfo("top-1m.csv")
        require(5_000_000 < info.file_size < 90_000_000, "Unexpected ranking size")
        count = 0
        with z.open(info) as f:
            for row in f:
                fields = row.strip().split(b",", 1)
                require(len(fields) == 2 and fields[0].isdigit(), "Invalid ranking row")
                count += 1
                host = fields[1].decode("utf-8", "replace").lower().strip(".")
                domain = ".".join(host.rsplit(".", 2)[-2:])
                if domain in candidates:
                    matched.add(domain)
        require(900_000 <= count <= 1_100_000 and len(matched) > 300, "Incomplete ranking")
    return matched


def allowed(d):
    return (ROOT.fullmatch(d) and d not in SHARED and d not in SKIP
            and not d.endswith((".cn", ".lan", ".arpa", ".local", ".test", ".invalid",
                                ".example", ".onion", ".internal", ".localhost"))
            and not re.search(r"(?:^|[-.])(?:test|staging|sandbox|telemetry|tracking)[.-]|-(?:pre|boe)\.", d))


def previous(path):
    return set(re.findall(r"^([a-z0-9.-]+) = server:", path.read_text(encoding="utf-8"), re.M))


def select(folder, target, weekly):
    upstream = domestic(folder / "cn.txt")
    cn, intl, ads, apps, services = categories(folder / "dlc.tar.gz")
    foreign = previous(target / GLOBAL)
    if weekly:
        foreign = INTERNATIONAL | {d for d in services & intl - cn - ads if allowed(d)}
    require({"openai.com", "github.com", "youtube.com"} <= foreign, "Missing CF services")
    candidates = {d for d in upstream - intl - ads - foreign - INTERNATIONAL if allowed(d)}
    lite = BASE & candidates
    ranked = ranking(folder / "top.zip", candidates) | ranking(folder / "app.zip", candidates)
    compact = lite | (EXTRA & candidates) | (candidates & cn & (ranked | apps))
    require(REQUIRED <= lite <= compact, "Missing core domains")
    require(not compact & foreign, "Conflicting DNS assignments")
    return {LITE: lite, COMPACT: compact, GLOBAL: foreign}


def render(name, domains):
    international = name == GLOBAL
    server = CF if international else ALI
    title = {LITE: "阿里 DoH · 国内常用域名", COMPACT: "阿里 DoH · 国内高频精简版",
             GLOBAL: "Cloudflare DoH · 指定域名"}[name]
    desc = ("国际服务使用 Cloudflare。已将 CF 设为默认时可选。"
            if international else "另含 .cn、.中国、.中國。国内轻量版与高频精简版二选一。")
    lines = [f"#!name = {title}", f"#!desc = {len(domains)} 个域名及子域名。{desc}",
             "#!homepage = https://github.com/miaoshououdezhi/Proxy/tree/main/Loon", "#!tag = DNS",
             "# https://github.com/v2fly/domain-list-community"]
    if not international:
        lines.append("# https://github.com/felixonmars/dnsmasq-china-list (Felix Yan, WTFPL v2)")
    if name == COMPACT:
        lines.append("# https://tranco-list.eu/  https://s3-us-west-1.amazonaws.com/umbrella-static/index.html")
    lines.extend("# " + s for s in V2_LICENSE.splitlines() if s.strip())
    lines += ["", "[Host]"]
    if not international:
        lines.extend(f"*.{suffix} = server:{server}" for suffix in SUFFIX)
    for d in sorted(domains):
        lines.extend([f"{d} = server:{server}", f"*.{d} = server:{server}"])
    return ("\n".join(lines) + "\n").encode("utf-8")


def validate(name, roots, content, old):
    lo, hi, cap, delta = LIMITS[name]
    require(lo <= len(roots) <= hi and len(content) <= cap, f"{name}: count/size limit")
    require(all(ROOT.fullmatch(d) and d not in SHARED and not d.endswith(".cn")
                and d not in {"alidns.com", "cloudflare-dns.com", "home.arpa"} for d in roots),
            f"{name}: unsafe root")
    require(len(old ^ roots) <= len(old) * delta, f"{name}: excessive domain churn")
    server = CF if name == GLOBAL else ALI
    expected = roots | {"*." + d for d in roots}
    if name != GLOBAL:
        expected |= {"*." + d for d in SUFFIX}
    records = [s for s in content.decode().splitlines() if s and not s.startswith("#")]
    require(records[0] == "[Host]" and len(records) == len(expected) + 1 and
            set(records[1:]) == {d + " = server:" + server for d in expected},
            f"{name}: invalid or duplicate mappings")


def build(folder, target, weekly):
    selected = select(folder, target, weekly)
    changes = {}
    for name, roots in selected.items():
        path = target / name
        content = render(name, roots) if weekly or name != GLOBAL else path.read_bytes()
        validate(name, roots, content, previous(path))
        if content != path.read_bytes():
            changes[name] = content
        print(f"{name}: {len(roots)} domains, {len(content)} bytes")
    # Validate the entire set before replacing files. CI commits the batch together.
    if changes:
        with tempfile.TemporaryDirectory(dir=target) as tmp:
            for name, content in changes.items():
                (Path(tmp) / name).write_bytes(content)
            for name in changes:
                (Path(tmp) / name).replace(target / name)
    return set(changes)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--weekly", action="store_true", help="Also refresh Cloudflare services")
    parser.add_argument("--inputs", type=Path, help="Use local snapshots for offline tests")
    parser.add_argument("--target", type=Path, default=Path("Loon/Plugins"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        folder = args.inputs or Path(tmp)
        if args.inputs is None:
            download(folder)
        build(folder, args.target, args.weekly)


if __name__ == "__main__":
    main()
