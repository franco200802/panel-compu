package com.panelcompu.app;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;

final class PanelAddress {
    private PanelAddress() {}

    private static URI httpAddress(String value) {
        if (value == null) return null;
        try {
            URI uri = new URI(value);
            String scheme = uri.getScheme();
            if ((!"http".equalsIgnoreCase(scheme) && !"https".equalsIgnoreCase(scheme))
                    || uri.getHost() == null || uri.getRawUserInfo() != null
                    || uri.getPort() == 0 || uri.getPort() > 65535
                    || uri.getRawAuthority().endsWith(":")) return null;
            return uri;
        } catch (URISyntaxException e) {
            return null;
        }
    }

    static String fromInput(String input) {
        if (input == null || input.trim().isEmpty()) return null;
        String text = input.trim();
        URI uri = httpAddress(text.contains("://") ? text : "http://" + text);
        if (uri == null || uri.getRawQuery() != null || uri.getRawFragment() != null) return null;
        String scheme = uri.getScheme().toLowerCase(Locale.ROOT);
        String host = uri.getHost().toLowerCase(Locale.ROOT);
        int port = uri.getPort();
        String suffix = port >= 0 ? ":" + port : ("https".equals(scheme) ? "" : ":8770");
        String path = uri.getRawPath();
        return scheme + "://" + host + suffix + path + (path.endsWith("/") ? "" : "/");
    }

    private static int effectivePort(URI uri) {
        return uri.getPort() >= 0 ? uri.getPort() : (usesHttps(uri) ? 443 : 80);
    }

    private static boolean usesHttps(URI uri) {
        return "https".equalsIgnoreCase(uri.getScheme());
    }

    static boolean usesHttps(String base) {
        URI uri = httpAddress(base);
        return uri != null && usesHttps(uri);
    }

    static boolean sameOrigin(String base, String request) {
        URI panel = httpAddress(base);
        URI target = httpAddress(request);
        return panel != null && target != null
                && panel.getScheme().equalsIgnoreCase(target.getScheme())
                && panel.getHost().equalsIgnoreCase(target.getHost())
                && effectivePort(panel) == effectivePort(target);
    }

    private static boolean isLanIpv4(String host) {
        if (host == null || !host.matches("(0|[1-9][0-9]{0,2})(\\.(0|[1-9][0-9]{0,2})){3}")) return false;
        String[] octets = host.split("\\.");
        for (String octet : octets) {
            if (Integer.parseInt(octet) > 255) return false;
        }
        int first = Integer.parseInt(octets[0]);
        return first > 0 && first != 127 && first < 224;
    }

    static String discovered(String host, int port) {
        return port > 0 && port <= 65535 && isLanIpv4(host) ? "http://" + host + ":" + port + "/" : "";
    }

    static boolean mayUseDiscoveredLan(String base) {
        URI uri = httpAddress(base);
        return uri != null && !usesHttps(uri) && "/".equals(uri.getRawPath()) && isLanIpv4(uri.getHost());
    }

    static boolean isSpotifyArtwork(String url) {
        URI uri = httpAddress(url);
        return uri != null && usesHttps(uri) && effectivePort(uri) == 443
                && "i.scdn.co".equalsIgnoreCase(uri.getHost())
                && uri.getRawPath().matches("/image/[0-9a-fA-F]{40}");
    }
}
