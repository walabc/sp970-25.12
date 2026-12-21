module("luci.controller.bbr", package.seeall)
function index()
	entry({"admin", "network", "bbr"}, cbi("bbr"), "BBR 拥塞控制", 102).dependent = true
end
