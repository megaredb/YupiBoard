package com.yupiboard.app;

import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    @Override
    protected void load() {
        super.load();
        bridge.setWebViewClient(new BackendPassthroughWebViewClient(bridge));
    }
}
