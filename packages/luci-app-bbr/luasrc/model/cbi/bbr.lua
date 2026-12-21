local sys = require "luci.sys"
require("nixio.fs")

local cur = "未知"
local f = io.open("/proc/sys/net/ipv4/tcp_congestion_control", "r")
if f then local v = f:read("*l"); f:close(); if v then cur = v end end
local state = (sys.call("sysctl net.ipv4.tcp_congestion_control 2>/dev/null | grep -q '= bbr'") == 0) and "运行中" or "未运行"

m = Map("bbr", "BBR 拥塞控制", string.format("当前 TCP 拥塞控制算法：<b>%s</b>；BBR 状态：<b>%s</b>。", cur, state))

s = m:section(TypedSection, "bbr", "设置")
s.anonymous = true
s.addremove = false

o = s:option(Flag, "enabled", "启用 BBR")
o.default = 1
o.rmempty = false
o.description = "启用后使用 BBR（需要 kmod-sched-bbr，已内置）；关闭后使用 cubic。修改保存后立即应用，并写入 /etc/sysctl.d/20-bbr.conf 以在重启后保持。"

function m.on_after_commit(self)
	sys.call("/etc/init.d/bbr restart >/dev/null 2>&1")
end

return m
