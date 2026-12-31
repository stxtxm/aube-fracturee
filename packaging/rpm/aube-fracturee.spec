%global debug_package %{nil}
%global game_version %{?game_version}%{!?game_version:0.0.0}
%global game_release %{?game_release}%{!?game_release:1}

Name:           aube-fracturee
Version:        %{game_version}
Release:        %{game_release}%{?dist}
Summary:        JRPG cyberpunk vu du dessus
License:        LicenseRef-Proprietary
URL:            https://github.com/stxtxm/aube-fracturee
Source0:        %{name}-%{version}.tar.gz
BuildArch:      x86_64

Requires:       xdg-utils
Requires:       libX11
Requires:       libXcursor
Requires:       libXext
Requires:       libXinerama
Requires:       libXi
Requires:       libXrandr
Requires:       libXrender
Requires:       libxkbcommon
Requires:       libglvnd-glx
Requires:       libglvnd-egl
Requires:       alsa-lib
Requires:       dbus-libs
Requires:       fontconfig
Requires:       freetype
Requires:       systemd-libs
Requires:       pulseaudio-libs
Requires:       libwayland-client
Requires:       libdecor
Recommends:     polkit

%description
Port-Brumaire n'a pas vu le soleil depuis neuf ans ; une entreprise vend
l'aube par abonnement. Aube Fracturée est un jeu de rôle en vue du dessus :
exploration, combats au tour par tour, armes laser, quêtes annexes et trois
fins.

%prep
%setup -q

%install
install -Dpm 0755 aube-fracturee.x86_64 %{buildroot}%{_bindir}/aube-fracturee
install -Dpm 0644 com.stxtxm.aubefracturee.desktop %{buildroot}%{_datadir}/applications/com.stxtxm.aubefracturee.desktop
install -Dpm 0644 aube-fracturee.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/aube-fracturee.svg
install -Dpm 0644 aube-fracturee-256.png %{buildroot}%{_datadir}/icons/hicolor/256x256/apps/aube-fracturee.png
install -Dpm 0644 com.stxtxm.aubefracturee.metainfo.xml %{buildroot}%{_datadir}/metainfo/com.stxtxm.aubefracturee.metainfo.xml

%files
%{_bindir}/aube-fracturee
%{_datadir}/applications/com.stxtxm.aubefracturee.desktop
%{_datadir}/icons/hicolor/scalable/apps/aube-fracturee.svg
%{_datadir}/icons/hicolor/256x256/apps/aube-fracturee.png
%{_datadir}/metainfo/com.stxtxm.aubefracturee.metainfo.xml
