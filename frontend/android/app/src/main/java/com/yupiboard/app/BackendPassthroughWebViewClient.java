package com.yupiboard.app;

import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import com.getcapacitor.Bridge;
import com.getcapacitor.BridgeWebViewClient;

/**
 * Capacitor answers every request to the app's own hostname from the bundled files. The deployed
 * site serves the API and media from that same host, so those paths must go to the network;
 * otherwise API calls would receive index.html.
 */
class BackendPassthroughWebViewClient extends BridgeWebViewClient {

    BackendPassthroughWebViewClient(Bridge bridge) {
        super(bridge);
    }

    @Override
    public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
        String path = request.getUrl().getPath();
        if (path != null && (path.startsWith("/api/") || path.startsWith("/media/"))) {
            return null;
        }
        return super.shouldInterceptRequest(view, request);
    }
}
