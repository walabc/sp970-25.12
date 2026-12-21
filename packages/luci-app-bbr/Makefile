include $(TOPDIR)/rules.mk
PKG_NAME:=luci-app-bbr
PKG_VERSION:=1.0
PKG_RELEASE:=1
PKG_LICENSE:=GPL-2.0
include $(INCLUDE_DIR)/package.mk
define Package/luci-app-bbr
  SECTION:=luci
  CATEGORY:=LuCI
  SUBMENU:=3. Applications
  TITLE:=BBR congestion control (Chinese UI)
  DEPENDS:=+luci-base +luci-compat +luci-lua-runtime +kmod-sched-bbr
  PKGARCH:=all
endef
define Package/luci-app-bbr/description
  Enable or disable BBR TCP congestion control using the existing kmod-sched-bbr.
endef
define Build/Compile
endef
define Package/luci-app-bbr/install
	$(INSTALL_DIR) $(1)/usr/lib/lua/luci/controller $(1)/usr/lib/lua/luci/model/cbi
	$(INSTALL_DATA) ./luasrc/controller/bbr.lua $(1)/usr/lib/lua/luci/controller/bbr.lua
	$(INSTALL_DATA) ./luasrc/model/cbi/bbr.lua $(1)/usr/lib/lua/luci/model/cbi/bbr.lua
	$(CP) ./root/* $(1)/
endef
$(eval $(call BuildPackage,luci-app-bbr))
