// ==UserScript==
// @name         ChatGPT - Autonomous Bridge Auto Send + Response
// @namespace    chatgpt-autonomous-bridge-response
// @version      1.6.0
// @description  v1.6.0 (GAP-F1640-10 R1): Waits for pasted bridge prompts (standalone HND trigger regex), sends once, captures live DOM conversation_url and assistant_message_id (failing closed PROVENANCE_UNAVAILABLE if absent), then writes schema 1.6.0 JSON to clipboard.
// @match        https://chatgpt.com/*
// @grant        GM_setClipboard
// @run-at       document-idle
// ==/UserScript==

(function () {
    'use strict';

    const MIN_WAIT_SECONDS = 15;
    const LARGE_PASTE_THRESHOLD = 200;
    const READY_STABLE_MS = 2500;
    const DOM_QUIET_MS = 1500;
    const POLL_MS = 400;
    const MAX_WAIT_MS = 5 * 60 * 1000;

    const RESPONSE_POLL_MS = 500;
    const RESPONSE_STABLE_MS = 5000; // 5.0 s stability threshold for unattended loops
    const RESPONSE_MAX_WAIT_MS = 30 * 60 * 1000;
    const COPIED_POPUP_MS = 15 * 1000; // 15s display for Power Automate completion detection

    let active = false;
    let pasteTime = 0;
    let pasteLength = 0;
    let readySince = null;
    let lastMutationTime = 0;
    let intervalId = null;
    let observer = null;
    let activeForm = null;

    let currentHandoffId = null;

    let responseWatchActive = false;
    let responseIntervalId = null;
    let responseWatchStartedAt = 0;

    let baselineAssistantCount = 0;
    let baselineLastAssistant = null;
    let baselineLastAssistantText = '';
    let baselineLastAssistantIdentity = null;

    let lastObservedResponseText = '';
    let responseTextStableSince = 0;
    let statusHideTimer = null;

    function findComposer() {
        const selectors = [
            '#prompt-textarea',
            'textarea[data-testid="prompt-textarea"]',
            'div#prompt-textarea[contenteditable="true"]',
            'div[contenteditable="true"][data-lexical-editor="true"]',
            'form div[contenteditable="true"]'
        ];

        for (const selector of selectors) {
            const element = document.querySelector(selector);
            if (element) return element;
        }

        return null;
    }

    function findSendButton() {
        const selectors = [
            '#composer-submit-button',
            'button[data-testid="send-button"]',
            'button[aria-label="Send prompt"]'
        ];

        for (const selector of selectors) {
            const button = document.querySelector(selector);
            if (button) return button;
        }

        return null;
    }

    function isVisible(element) {
        if (!element) return false;

        const rect = element.getBoundingClientRect();
        if (rect.width === 0 || rect.height === 0) return false;

        const style = window.getComputedStyle(element);

        return !(
            style.display === 'none' ||
            style.visibility === 'hidden'
        );
    }

    function isSendButtonReady(button) {
        if (!button) return false;
        if (button.disabled) return false;
        if (button.getAttribute('aria-disabled') === 'true') return false;
        if (!isVisible(button)) return false;

        const style = window.getComputedStyle(button);
        if (style.pointerEvents === 'none') return false;

        return true;
    }

    function isComposerProcessing() {
        const scope = activeForm || document;

        const selectors = [
            '[role="progressbar"]',
            '[aria-label*="upload" i]',
            '[aria-label*="processing" i]',
            '[aria-label*="loading" i]',
            '[data-testid*="upload" i]',
            '[data-testid*="progress" i]',
            '[data-testid*="loading" i]',
            '[class*="uploading" i]',
            '[class*="progress" i]'
        ];

        for (const selector of selectors) {
            const elements = scope.querySelectorAll(selector);
            for (const element of elements) {
                if (isVisible(element)) return true;
            }
        }

        return false;
    }

    function extractHandoffId(text) {
        const match = text.match(/^\s*\[BRIDGE_HANDOFF_ID=(HND-[A-Za-z0-9_-]+)\]\s*$/m);
        return match ? match[1].trim() : null;
    }

    function captureVerifiedDomProvenance(assistantNode) {
        const convUrl = (window.location.origin || '') + (window.location.pathname || '');
        const urlOk = /^https:\/\/chatgpt\.com\/c\/[A-Za-z0-9-]+$/.test(convUrl);
        let msgId = '';
        if (assistantNode) {
            const direct = assistantNode.getAttribute('data-message-id');
            const container = assistantNode.closest ? assistantNode.closest('[data-message-id]') : null;
            const child = assistantNode.querySelector ? assistantNode.querySelector('[data-message-id]') : null;
            msgId = (direct || (container && container.getAttribute('data-message-id')) || (child && child.getAttribute('data-message-id')) || '').trim();
        }
        if (!urlOk || !msgId) {
            return { ok: false, conversation_url: null, assistant_message_id: null };
        }
        return { ok: true, conversation_url: convUrl, assistant_message_id: msgId };
    }

    // ============================================================
    // CONNECTION PROBLEM DETECTION
    // ============================================================

    function getChatGPTConnectionProblem() {
        const text = document.body.innerText || '';

        if (text.includes('Connection interrupted. Waiting for the complete answer')) {
            return 'CONNECTION_INTERRUPTED';
        }

        if (text.includes('Network error')) {
            return 'NETWORK_ERROR';
        }

        if (text.includes('Something went wrong')) {
            return 'SOMETHING_WENT_WRONG';
        }

        const errorBanner = document.querySelector(
            '[class*="border-red"], [class*="text-red"], [data-testid*="error"]'
        );
        if (errorBanner && isVisible(errorBanner)) {
            const bannerText = (errorBanner.innerText || '').trim();
            if (
                bannerText.toLowerCase().includes('error') ||
                bannerText.toLowerCase().includes('interrupted')
            ) {
                return bannerText.substring(0, 60);
            }
        }

        return null;
    }

    // ============================================================
    // STATUS PANEL (CAPTURED FOR PAD WAIT FOR WINDOW/WEB CONTENT)
    // ============================================================

    const panel = document.createElement('div');
    panel.id = 'ag-bridge-status-panel';
    panel.setAttribute('data-bridge-state', 'IDLE');
    panel.setAttribute('data-bridge-handoff-id', '');

    function resetPanelStyle() {
        Object.assign(panel.style, {
            position: 'fixed',
            right: '20px',
            bottom: '105px',
            zIndex: '2147483647',
            minWidth: '240px',
            maxWidth: '380px',
            padding: '11px 13px',
            borderRadius: '12px',
            background: 'rgba(20,20,20,0.95)',
            color: 'white',
            border: '1px solid rgba(255,255,255,0.18)',
            boxShadow: '0 5px 22px rgba(0,0,0,0.35)',
            fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif',
            fontSize: '13px',
            fontWeight: 'normal',
            textAlign: 'left',
            display: 'none'
        });
    }

    resetPanelStyle();

    const statusText = document.createElement('div');
    statusText.id = 'ag-bridge-status-text';
    statusText.textContent = 'Ready';

    Object.assign(statusText.style, {
        whiteSpace: 'pre-line',
        lineHeight: '1.45'
    });

    const cancelButton = document.createElement('button');
    cancelButton.id = 'ag-bridge-cancel-btn';
    cancelButton.textContent = '✕ Cancel Auto-Send';

    Object.assign(cancelButton.style, {
        width: '100%',
        border: '1px solid rgba(255,255,255,0.25)',
        borderRadius: '7px',
        padding: '7px',
        marginTop: '9px',
        cursor: 'pointer',
        background: 'transparent',
        color: 'white',
        display: 'none'
    });

    panel.appendChild(statusText);
    panel.appendChild(cancelButton);
    document.body.appendChild(panel);

    function setBridgeState(state, handoffId = '') {
        panel.setAttribute('data-bridge-state', state);
        panel.setAttribute('data-bridge-handoff-id', handoffId || '');
        try {
            document.documentElement.setAttribute('data-ag-bridge-status', state);
            document.documentElement.setAttribute('data-ag-bridge-id', handoffId || '');
        } catch (e) {}
    }

    function showStatus(text) {
        if (statusHideTimer) {
            clearTimeout(statusHideTimer);
            statusHideTimer = null;
        }

        panel.style.display = 'block';
        statusText.textContent = text;
    }

    function hideStatusAfter(milliseconds) {
        if (statusHideTimer) {
            clearTimeout(statusHideTimer);
        }

        statusHideTimer = setTimeout(function () {
            panel.style.display = 'none';
            statusHideTimer = null;
            resetPanelStyle();
            setBridgeState('IDLE', '');
        }, milliseconds);
    }

    // ============================================================
    // BRIDGE CLIPBOARD & DOM PAYLOAD
    // ============================================================

    function writeBridgePayload(status, response = '', error = '', provenance = null) {
        if (!currentHandoffId) return false;

        const payload = {
            capture_schema_version: '1.6.0',
            bridge_handoff_id: currentHandoffId,
            status,
            copied_at: new Date().toISOString(),
            conversation_url: provenance && provenance.ok ? provenance.conversation_url : null,
            assistant_message_id: provenance && provenance.ok ? provenance.assistant_message_id : null,
            response_chars: response ? response.length : 0
        };

        if (status === 'OK') {
            if (!provenance || !provenance.ok) {
                payload.status = 'PROVENANCE_UNAVAILABLE';
                payload.error = 'DOM_PROVENANCE_UNAVAILABLE';
                payload.response_chars = 0;
            } else {
                payload.response = response;
            }
        } else {
            payload.error = error || 'UNKNOWN_ERROR';
        }

        try {
            GM_setClipboard(JSON.stringify(payload), 'text');
            console.log('[Bridge Response] Clipboard payload:', payload);
            return true;
        } catch (e) {
            console.error('[Bridge Response] GM_setClipboard failed:', e);
            return false;
        }
    }

    function failBridge(errorCode, message) {
        writeBridgePayload('ERROR', '', errorCode);
        setBridgeState('ERROR', currentHandoffId);

        if (currentHandoffId) {
            try {
                localStorage.setItem(
                    'AG_BRIDGE_LAST_RESULT',
                    JSON.stringify({
                        bridge_handoff_id: currentHandoffId,
                        status: 'ERROR',
                        copied_at: new Date().toISOString(),
                        error: errorCode,
                        message: message || errorCode
                    })
                );
            } catch (storageErr) {
                console.warn('[Bridge Response] Failed to set localStorage failure signals:', storageErr);
            }
        }

        Object.assign(panel.style, {
            background: 'rgba(160, 20, 20, 0.97)',
            border: '3px solid white',
            fontSize: '14px',
            fontWeight: '700',
            color: '#ffffff',
            textAlign: 'center'
        });

        showStatus(
            `❌ BRIDGE ERROR\n` +
            `${currentHandoffId || 'NO_HANDOFF_ID'}\n` +
            `${message || errorCode}`
        );

        hideStatusAfter(COPIED_POPUP_MS);
    }

    // ============================================================
    // CLEANUP
    // ============================================================

    function cleanupAutoSend(message = null, hideDelay = 3000) {
        active = false;
        readySince = null;
        cancelButton.style.display = 'none';

        if (intervalId) {
            clearInterval(intervalId);
            intervalId = null;
        }

        if (observer) {
            observer.disconnect();
            observer = null;
        }

        activeForm = null;

        if (message) {
            showStatus(message);
            hideStatusAfter(hideDelay);
        }
    }

    function stopResponseWatch() {
        responseWatchActive = false;

        if (responseIntervalId) {
            clearInterval(responseIntervalId);
            responseIntervalId = null;
        }

        responseTextStableSince = 0;
        lastObservedResponseText = '';

        baselineAssistantCount = 0;
        baselineLastAssistant = null;
        baselineLastAssistantText = '';
        baselineLastAssistantIdentity = null;
    }

    // ============================================================
    // CANCEL BUTTON
    // ============================================================

    cancelButton.addEventListener('click', function () {
        if (active) {
            cleanupAutoSend();
            if (currentHandoffId) {
                failBridge('AUTO_SEND_CANCELLED', 'Auto-send was cancelled.');
            } else {
                showStatus('🚫 Auto-send cancelled');
                hideStatusAfter(3000);
            }
            return;
        }

        if (responseWatchActive) {
            stopResponseWatch();
            if (currentHandoffId) {
                failBridge('RESPONSE_WATCH_CANCELLED', 'Response watch was cancelled.');
            } else {
                showStatus('🚫 Automatic response watch cancelled');
                hideStatusAfter(3000);
            }
        }
    });

    // ============================================================
    // COMPOSER MUTATION WATCH
    // ============================================================

    function startMutationWatcher() {
        const composer = findComposer();
        if (!composer) {
            activeForm = null;
            return;
        }

        activeForm = composer.closest('form');
        const target = activeForm || composer;

        lastMutationTime = Date.now();

        observer = new MutationObserver(function () {
            lastMutationTime = Date.now();
            readySince = null;
        });

        observer.observe(target, {
            childList: true,
            subtree: true,
            attributes: true,
            characterData: true
        });
    }

    // ============================================================
    // ASSISTANT RESPONSE DETECTION
    // ============================================================

    function getAssistantMessages() {
        return Array.from(
            document.querySelectorAll('[data-message-author-role="assistant"]')
        );
    }

    function getAssistantResponseText(assistantMessage) {
        if (!assistantMessage) return '';
        return (assistantMessage.innerText || assistantMessage.textContent || '').trim();
    }

    function getAssistantMessageIdentity(message) {
        if (!message) return null;

        const directId = message.getAttribute('data-message-id');
        if (directId) return `message:${directId}`;

        const idContainer = message.closest('[data-message-id]');
        if (idContainer) {
            const id = idContainer.getAttribute('data-message-id');
            if (id) return `message:${id}`;
        }

        const turn = message.closest('[data-testid^="conversation-turn-"]');
        if (turn) {
            const testId = turn.getAttribute('data-testid');
            if (testId) return `turn:${testId}`;
        }

        return null;
    }

    function captureAssistantBaseline() {
        const messages = getAssistantMessages();
        const last = messages.length ? messages[messages.length - 1] : null;

        return {
            count: messages.length,
            last,
            lastText: getAssistantResponseText(last),
            lastIdentity: getAssistantMessageIdentity(last)
        };
    }

    function findNewAssistantMessage() {
        const messages = getAssistantMessages();
        if (!messages.length) return null;

        const latest = messages[messages.length - 1];
        const latestText = getAssistantResponseText(latest);
        const latestIdentity = getAssistantMessageIdentity(latest);

        if (messages.length > baselineAssistantCount) {
            return latest;
        }

        if (
            latestIdentity &&
            baselineLastAssistantIdentity &&
            latestIdentity !== baselineLastAssistantIdentity
        ) {
            return latest;
        }

        if (latest !== baselineLastAssistant && latestText) {
            const knownSameMessage =
                latestIdentity &&
                baselineLastAssistantIdentity &&
                latestIdentity === baselineLastAssistantIdentity;

            if (!knownSameMessage) return latest;
        }

        if (
            latestText &&
            baselineLastAssistantText &&
            latestText !== baselineLastAssistantText
        ) {
            return latest;
        }

        return null;
    }

    // ============================================================
    // CHATGPT GENERATION STATE
    // ============================================================

    function isChatGPTGenerating() {
        const selectors = [
            'button[data-testid="stop-button"]',
            'button[aria-label*="stop generating" i]',
            'button[aria-label*="stop streaming" i]',
            'button[aria-label*="stop response" i]'
        ];

        for (const selector of selectors) {
            const buttons = document.querySelectorAll(selector);
            for (const button of buttons) {
                if (isVisible(button)) return true;
            }
        }

        return false;
    }

    // ============================================================
    // FINISH RESPONSE (HIGH VISIBILITY SUCCESS BANNER FOR PAD)
    // ============================================================

    function finishResponse(assistantMessage) {
        const text = getAssistantResponseText(assistantMessage);

        if (!text) {
            stopResponseWatch();
            failBridge('EMPTY_RESPONSE', 'ChatGPT response was empty.');
            return;
        }

        let copied = false;

        if (currentHandoffId) {
            const prov = captureVerifiedDomProvenance(assistantMessage);
            if (!prov.ok) {
                stopResponseWatch();
                writeBridgePayload('PROVENANCE_UNAVAILABLE', '', 'DOM_PROVENANCE_UNAVAILABLE', null);
                setBridgeState('ERROR', currentHandoffId);
                showStatus('⚠️ PROVENANCE UNAVAILABLE\\n' + currentHandoffId + '\\nMissing /c/<id> URL or data-message-id');
                hideStatusAfter(COPIED_POPUP_MS);
                return;
            }
            copied = writeBridgePayload('OK', text, '', prov);

            try {
                localStorage.setItem(
                    'AG_BRIDGE_LAST_RESULT',
                    JSON.stringify({
                        capture_schema_version: '1.6.0',
                        bridge_handoff_id: currentHandoffId,
                        status: 'OK',
                        copied_at: new Date().toISOString(),
                        conversation_url: prov.conversation_url,
                        assistant_message_id: prov.assistant_message_id,
                        response_chars: text.length
                    })
                );
            } catch (storageErr) {
                console.warn('[Bridge Response] Failed to set localStorage signals:', storageErr);
            }
        } else {
            try {
                GM_setClipboard(text, 'text');
                copied = true;
            } catch (e) {
                console.error('[Bridge Response] Manual response copy failed:', e);
            }
        }

        stopResponseWatch();
        cancelButton.style.display = 'none';

        if (copied) {
            setBridgeState('COPIED', currentHandoffId);

            // Distinctive high-contrast completion panel for Power Automate detection
            Object.assign(panel.style, {
                background: 'rgba(0, 120, 50, 0.97)',
                border: '3px solid white',
                fontSize: '16px',
                fontWeight: '700',
                color: '#ffffff',
                boxShadow: '0 8px 32px rgba(0,0,0,0.6)',
                padding: '14px 18px',
                textAlign: 'center'
            });

            showStatus(
                `✅ BRIDGE RESPONSE COPIED\n` +
                `${currentHandoffId || ''}\n` +
                `Clipboard JSON ready`
            );
        } else {
            showStatus('⚠️ Response finished, but clipboard copy failed.');
        }

        hideStatusAfter(COPIED_POPUP_MS);
    }

    // ============================================================
    // RESPONSE POLLING
    // ============================================================

    function checkForFinishedResponse() {
        if (!responseWatchActive) return;

        const now = Date.now();
        const elapsed = now - responseWatchStartedAt;

        if (elapsed > RESPONSE_MAX_WAIT_MS) {
            stopResponseWatch();
            if (currentHandoffId) {
                failBridge('RESPONSE_TIMEOUT', 'No completed new ChatGPT response was detected.');
            } else {
                showStatus('⚠️ Auto-copy timed out.\nNo completed new response was detected.');
                hideStatusAfter(COPIED_POPUP_MS);
            }
            return;
        }

        const connectionProblem = getChatGPTConnectionProblem();
        if (connectionProblem) {
            responseTextStableSince = 0;
            showStatus(
                `⚠️ ChatGPT connection problem\n` +
                `${currentHandoffId || ''}\n` +
                `${connectionProblem}\n` +
                `Waiting for recovery...`
            );
            return;
        }

        const assistantMessage = findNewAssistantMessage();

        if (!assistantMessage) {
            showStatus(
                currentHandoffId
                    ? `✅ Prompt sent\n${currentHandoffId}\n🤖 Waiting for ChatGPT...`
                    : '✅ Prompt sent\n🤖 Waiting for new ChatGPT response...'
            );
            return;
        }

        const responseText = getAssistantResponseText(assistantMessage);

        if (responseText !== lastObservedResponseText) {
            lastObservedResponseText = responseText;
            responseTextStableSince = now;

            showStatus(
                currentHandoffId
                    ? `🤖 ChatGPT responding\n${currentHandoffId}\n📋 Bridge watcher armed`
                    : '🤖 ChatGPT is responding...\n📋 Auto-copy armed.'
            );
            return;
        }

        if (!responseTextStableSince) {
            responseTextStableSince = now;
            return;
        }

        if (isChatGPTGenerating()) {
            showStatus(
                currentHandoffId
                    ? `🤖 ChatGPT still generating\n${currentHandoffId}`
                    : '🤖 ChatGPT is still generating...\n📋 Will copy automatically when finished.'
            );
            return;
        }

        const stableFor = now - responseTextStableSince;

        if (stableFor < RESPONSE_STABLE_MS) {
            const remaining = Math.ceil((RESPONSE_STABLE_MS - stableFor) / 1000);
            showStatus(
                currentHandoffId
                    ? `✅ Response appears finished\n${currentHandoffId}\n🔎 Verifying stability (${remaining}s)`
                    : `✅ Response appears finished\n🔎 Verifying stability (${remaining}s)...`
            );
            return;
        }

        finishResponse(assistantMessage);
    }

    // ============================================================
    // RESPONSE WATCH START
    // ============================================================

    function startResponseWatch(baseline) {
        stopResponseWatch();

        resetPanelStyle();
        setBridgeState('GENERATING', currentHandoffId);

        responseWatchActive = true;
        responseWatchStartedAt = Date.now();
        baselineAssistantCount = baseline.count;
        baselineLastAssistant = baseline.last;
        baselineLastAssistantText = baseline.lastText || '';
        baselineLastAssistantIdentity = baseline.lastIdentity || null;

        lastObservedResponseText = '';
        responseTextStableSince = 0;

        cancelButton.style.display = 'block';

        showStatus(
            currentHandoffId
                ? `✅ Message sent once\n${currentHandoffId}\n🤖 Waiting for ChatGPT response`
                : '✅ Message sent\n🤖 Waiting for the newest ChatGPT response...'
        );

        responseIntervalId = setInterval(checkForFinishedResponse, RESPONSE_POLL_MS);
    }

    // ============================================================
    // SEND
    // ============================================================

    function sendNow() {
        const button = findSendButton();

        if (!isSendButtonReady(button)) {
            readySince = null;
            return false;
        }

        const assistantBaseline = captureAssistantBaseline();

        console.log('[Autonomous Bridge] Clicking Send exactly once.', currentHandoffId || '(manual paste)');

        cleanupAutoSend();
        button.click();
        startResponseWatch(assistantBaseline);

        return true;
    }

    // ============================================================
    // AUTO SEND READY CHECK
    // ============================================================

    function checkReadyState() {
        if (!active) return;

        const now = Date.now();
        const elapsed = now - pasteTime;
        const elapsedSeconds = Math.floor(elapsed / 1000);
        const minimumWaitMs = MIN_WAIT_SECONDS * 1000;

        if (elapsed > MAX_WAIT_MS) {
            cleanupAutoSend();
            if (currentHandoffId) {
                failBridge('PASTE_READY_TIMEOUT', 'Message was NOT automatically sent.');
            } else {
                showStatus('⚠️ Timed out. Message was NOT automatically sent.');
                hideStatusAfter(3000);
            }
            return;
        }

        if (elapsed < minimumWaitMs) {
            const remaining = Math.ceil((minimumWaitMs - elapsed) / 1000);
            showStatus(
                currentHandoffId
                    ? `📋 Bridge paste detected\n${currentHandoffId}\n${pasteLength.toLocaleString()} chars\n⏳ Minimum wait: ${remaining}s`
                    : `📋 Large paste detected (${pasteLength.toLocaleString()} chars)\n⏳ Minimum wait: ${remaining}s`
            );
            readySince = null;
            return;
        }

        const sendButton = findSendButton();

        if (!isSendButtonReady(sendButton)) {
            showStatus(`⏳ ${elapsedSeconds}s — waiting for ChatGPT to enable Send...`);
            readySince = null;
            return;
        }

        if (isComposerProcessing()) {
            showStatus(`📎 ${elapsedSeconds}s — attachment still processing...`);
            readySince = null;
            return;
        }

        const quietFor = now - lastMutationTime;

        if (quietFor < DOM_QUIET_MS) {
            showStatus(`🔄 ${elapsedSeconds}s — ChatGPT is still updating the paste...`);
            readySince = null;
            return;
        }

        if (readySince === null) {
            readySince = now;
            showStatus('✅ Upload appears ready — verifying...');
            return;
        }

        const stableFor = now - readySince;

        if (stableFor < READY_STABLE_MS) {
            const remaining = Math.ceil((READY_STABLE_MS - stableFor) / 1000);
            showStatus(`✅ Ready — sending in ${remaining}s`);
            return;
        }

        sendNow();
    }

    // ============================================================
    // PASTE WATCH
    // ============================================================

    function startPasteWatch(text) {
        cleanupAutoSend();
        stopResponseWatch();

        resetPanelStyle();

        currentHandoffId = extractHandoffId(text);
        active = true;
        pasteLength = text.length;
        pasteTime = Date.now();
        readySince = null;
        lastMutationTime = Date.now();

        setBridgeState('WAITING', currentHandoffId);

        cancelButton.style.display = 'block';

        showStatus(
            currentHandoffId
                ? `📋 Bridge paste detected\n${currentHandoffId}\n${text.length.toLocaleString()} characters`
                : `📋 Large paste detected\n${text.length.toLocaleString()} characters\n⏳ Waiting at least ${MIN_WAIT_SECONDS}s...`
        );

        setTimeout(function () {
            if (active) startMutationWatcher();
        }, 100);

        intervalId = setInterval(checkReadyState, POLL_MS);
    }

    // ============================================================
    // PASTE EVENT
    // ============================================================

    document.addEventListener(
        'paste',
        function (event) {
            const composer = findComposer();
            if (!composer) return;

            if (event.target !== composer && !composer.contains(event.target)) {
                return;
            }

            let text = '';
            try {
                text = event.clipboardData?.getData('text/plain') || '';
            } catch (error) {
                console.warn('[Autonomous Bridge] Could not inspect clipboard:', error);
                return;
            }

            if (!text) return;

            const handoffId = extractHandoffId(text);

            console.log('[Autonomous Bridge] Paste:', text.length, 'characters; handoff:', handoffId);

            if (!handoffId && text.length < LARGE_PASTE_THRESHOLD) {
                return;
            }

            // Intentionally do NOT call preventDefault().
            // Allows ChatGPT to naturally process and convert the large paste into an attachment.
            startPasteWatch(text);
        },
        true
    );

    // ============================================================
    // BLOCK ENTER WHILE AUTO-SEND IS ARMING
    // ============================================================

    document.addEventListener(
        'keydown',
        function (event) {
            if (!active) return;

            const composer = findComposer();
            if (!composer) return;

            if (event.target !== composer && !composer.contains(event.target)) {
                return;
            }

            if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                event.stopPropagation();
                event.stopImmediatePropagation();

                showStatus('🛑 Enter blocked — waiting for the pasted prompt to become safe to send.');
            }
        },
        true
    );

    // ============================================================
    // ESCAPE CANCEL
    // ============================================================

    document.addEventListener(
        'keydown',
        function (event) {
            if (event.key !== 'Escape') return;

            if (active) {
                cleanupAutoSend();
                if (currentHandoffId) {
                    failBridge('AUTO_SEND_CANCELLED', 'Auto-send was cancelled with Escape.');
                } else {
                    showStatus('🚫 Auto-send cancelled');
                    hideStatusAfter(3000);
                }
                return;
            }

            if (responseWatchActive) {
                stopResponseWatch();
                if (currentHandoffId) {
                    failBridge('RESPONSE_WATCH_CANCELLED', 'Response watch was cancelled with Escape.');
                } else {
                    showStatus('🚫 Automatic response copy cancelled');
                    hideStatusAfter(3000);
                }
            }
        },
        true
    );

    console.log('[ChatGPT Autonomous Bridge Auto Send + Response] v1.2.0 loaded.');
})();
