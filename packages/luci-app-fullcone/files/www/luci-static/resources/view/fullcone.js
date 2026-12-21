'use strict';
'require view';
'require form';
'require fs';
'require poll';
'require dom';

// Which inbound flow lists are expanded, kept across the 5 s status refresh.
const flowsOpen = { udp: false, tcp: false };

function get状态() {
	return fs.exec_direct('/usr/share/fullcone/fullcone.sh', [ 'status' ], 'json').catch(() => null);
}

// Conntrack prints IPv6 uncompressed; shorten it as RFC 5952 does (longest run of 2+ zero groups).
function ip6short(a) {
	const g = a.split(':').map(x => x.replace(/^0+(?=.)/, ''));
	let best = -1, len = 1;

	for (let i = 0; i < g.length; i++) {
		let j = i;
		while (j < g.length && g[j] === '0')
			j++;
		if (j - i > len) {
			best = i;
			len = j - i;
		}
		i = j;
	}

	return best < 0 ? g.join(':') : g.slice(0, best).join(':') + '::' + g.slice(best + len).join(':');
}

function hostPort(ip, port) {
	return ip.indexOf(':') < 0 ? ip + ':' + port : '[' + ip6short(ip) + ']:' + port;
}

function renderFlows(st, proto) {
	const n = st['inbound_' + proto] ?? 0;
	const flows = (st.flows || []).filter(f => f.proto === proto);

	if (!flows.length)
		return String(n);

	const attrs = { toggle: ev => flowsOpen[proto] = ev.target.open };
	if (flowsOpen[proto])
		attrs.open = '';

	return E('details', attrs, [
		E('summary', { 'style': 'cursor:pointer' }, String(n)),
		E('table', { 'class': 'table' }, [
			E('tr', { 'class': 'tr table-titles' }, [
				E('th', { 'class': 'th' }, _('远端')),
				E('th', { 'class': 'th' }, _('WAN 端口')),
				E('th', { 'class': 'th' }, _('LAN 主机')),
				E('th', { 'class': 'th' }, _('过期时间'))
			]),
			...flows.map(f => E('tr', { 'class': 'tr' }, [
				E('td', { 'class': 'td' }, hostPort(f.remote, f.rport)),
				E('td', { 'class': 'td' }, String(f.port)),
				E('td', { 'class': 'td' }, hostPort(f.lan, f.lport)),
				E('td', { 'class': 'td' }, '%ds'.format(f.timeout))
			]))
		]),
		n > flows.length ? E('em', {}, _('仅显示前 %d 条').format(flows.length)) : ''
	]);
}

function render状态(st) {
	if (!st)
		return E('em', {}, _('状态不可用'));

	const modes = {
		fullcone: st.tcp ? _('已启用：LAN 的 UDP 和 TCP 使用全锥形 NAT') : _('已启用：LAN 的 UDP 使用全锥形 NAT'),
		fallback: _('已启用，但规则加载失败：使用普通地址伪装（请查看系统日志）'),
		disabled: _('已禁用：使用普通地址伪装'),
		broken: _('状态不一致：请重新加载防火墙')
	};
	const ipv6 = {
		off: _('关闭'),
		active: _('对 %s 生效').format(st.lan6 || '-'),
		inactive: _('已设置但未生效：没有防火墙区域对 IPv6 启用地址伪装（masq6），或没有 IPv6 LAN 子网（请查看系统日志）')
	};
	const rows = [
		[ _('模式'), (modes[st.mode] || st.mode) + (st.forced ? ' ' + _('（已强制启用，未保存到配置）') : '') ],
		[ _('IPv6（NAT66）'), ipv6[st.ipv6] || ipv6.off ],
		[ _('规则后端'), st.backend === 'legacy' ? _('旧版 iptables') : _('nftables') ],
		[ _('内核模块'), st.module_已加载 ? _('已加载') : _('not 已加载') ],
		[ _('LAN 子网'), st.lan || '-' ],
		[ _('WAN 设备'), st.wan || '-' ],
		[ _('发往 LAN 的入站 UDP 流'), renderFlows(st, 'udp') ],
		[ _('发往 LAN 的入站 TCP 流'), renderFlows(st, 'tcp') ]
	];

	return E('table', { 'class': 'table' }, rows.map(r => E('tr', { 'class': 'tr' }, [
		E('td', { 'class': 'td left', 'width': '33%' }, r[0]),
		E('td', { 'class': 'td left' }, r[1])
	])));
}

return view.extend({
	load() {
		return get状态();
	},

	render(st) {
		const m = new form.Map('fullcone', _('全锥形 NAT'),
			_('对来自 LAN 的 UDP 提供端点无关映射和过滤（NAT1），可选 TCP 以及对 IPv6 做地址伪装。'));
		const s = m.section(form.NamedSection, 'main', 'fullcone', _('设置'));
		let o;

		o = s.option(form.Flag, 'enabled', _('启用'));
		o.rmempty = false;

		o = s.option(form.Flag, 'tcp', _('TCP'),
			_('Also full cone for TCP: anyone on the internet can open a TCP connection to a port a LAN 主机 has connected from, while that connection lasts. 关闭: TCP keeps the normal masquerade.'));
		o.rmempty = false;

		o = s.option(form.Flag, 'ipv6', _('IPv6（NAT66）'),
			_('同时为路由器做地址伪装的 IPv6（WAN 区域启用 masq6，例如 LAN 仅有 ULA 地址）启用全锥形。未启用 masq6 时无效：LAN 配置公网 IPv6 地址时不做 NAT。'));
		o.rmempty = false;

		o = s.option(form.ListValue, 'backend', _('规则后端'),
			_('规则写入位置。若路由器上的容器（如 Kubernetes 的 calico-node、kube-proxy）会读取 iptables 表，请选择旧版 iptables：它们无法读取使用 FULLCONENAT 的 nftables 规则。'));
		o.value('nft', _('nftables（iptables-nft）'));
		o.value('legacy', _('旧版 iptables'));
		o.default = 'nft';

		o = s.option(form.Value, 'lan_subnet', _('LAN 子网'),
			_('使用全锥形 NAT 的 IPv4 子网。留空则根据 lan 接口推导。'));
		o.datatype = 'cidr4';
		o.placeholder = st?.lan || '';

		o = s.option(form.Value, 'lan6_subnet', _('LAN IPv6 子网'),
			_('使用全锥形 NAT66 的 IPv6 子网。留空则使用 ULA 前缀。'));
		o.datatype = 'cidr6';
		o.placeholder = st?.lan6 || '';
		o.depends('ipv6', '1');

		o = s.option(form.Value, 'wan_device', _('WAN 设备'),
			_('出口设备。留空则根据 wan 接口推导（PPPoE 时为 pppoe-wan）。'));
		o.placeholder = st?.wan || '';

		o = s.option(form.DynamicList, 'exclude_port', _('排除的入站端口'),
			_('发往这些端口的入站 UDP（以及启用后的 TCP）不会转发到 LAN，从而保留给路由器自身服务。'));
		o.datatype = 'port';

		return m.render().then(node => {
			const box = E('div', { 'class': 'cbi-section' }, [
				E('h3', {}, _('状态')),
				E('div', { 'id': 'fullcone-status' }, render状态(st))
			]);

			node.insertBefore(box, node.querySelector('.cbi-section'));
			poll.add(() => get状态().then(st =>
				dom.content(document.getElementById('fullcone-status'), render状态(st))), 5);

			return node;
		});
	}
});
