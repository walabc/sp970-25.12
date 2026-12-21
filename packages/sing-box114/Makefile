# sing-box 1.14.3 for homeproxy-w.  The 25.12 packages feed still carries
# 1.13.21, whose DNS rule schema is incompatible with homeproxy-w's 1.14+
# response-matching rules.  Installing the same binary as /usr/bin/sing-box
# under a distinct package name avoids clashing with the feed's sing-box.
include $(TOPDIR)/rules.mk

PKG_NAME:=sing-box114
PKG_VERSION:=1.14.3
# The upstream tarball extracts to sing-box-<version>/; align PKG_BUILD_DIR so
# the Go module root (go.mod) is in the build directory.
PKG_BUILD_DIR:=$(BUILD_DIR)/sing-box-$(PKG_VERSION)
PKG_RELEASE:=1
PKG_SOURCE:=sing-box-$(PKG_VERSION).tar.gz
PKG_SOURCE_URL:=https://codeload.github.com/SagerNet/sing-box/tar.gz/v$(PKG_VERSION)?
PKG_HASH:=9a8e3712a5f611ad95f1d16874bbdcdffbd3b8eed16dae2d71ce7042a33c3386
PKG_LICENSE:=GPL-3.0-or-later
PKG_LICENSE_FILES:=LICENSE
PKG_MAINTAINER:=SP970 integration (sing-box upstream)

PKG_BUILD_DEPENDS:=golang/host
PKG_BUILD_PARALLEL:=1
PKG_BUILD_FLAGS:=no-mips16
GO_PKG:=github.com/sagernet/sing-box
GO_PKG_BUILD_PKG:=$(GO_PKG)/cmd/sing-box
GO_PKG_LDFLAGS:=-checklinkname=0
GO_PKG_LDFLAGS_X:=$(GO_PKG)/constant.Version=$(PKG_VERSION)
GO_PKG_TAGS:=with_gvisor,with_quic,with_utls,with_wireguard,with_clash_api,with_tailscale,badlinkname,tfogo_checklinkname0

include $(INCLUDE_DIR)/package.mk
include $(TOPDIR)/feeds/packages/lang/golang/golang-package.mk

define Package/sing-box114
  SECTION:=net
  CATEGORY:=Network
  TITLE:=sing-box 1.14.3 for homeproxy-w
  URL:=https://sing-box.sagernet.org
  DEPENDS:=+ca-bundle +kmod-inet-diag +kmod-tun
endef

define Package/sing-box114/description
  sing-box 1.14.3 universal proxy platform (binary installed as /usr/bin/sing-box).
  Used by luci-app-homeproxy (walabc/homeproxy-w) which requires the 1.14 DNS rule schema.
endef

define Build/Compile
	$(call GoPackage/Build/Compile)
endef

define Package/sing-box114/install
	$(INSTALL_DIR) $(1)/usr/bin
	$(INSTALL_BIN) $(GO_PKG_BUILD_BIN_DIR)/sing-box $(1)/usr/bin/sing-box
endef

$(eval $(call BuildPackage,sing-box114))
