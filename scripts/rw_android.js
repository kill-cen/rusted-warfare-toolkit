'use strict';
/*
 * 铁锈战争 (Rusted Warfare) Android 内存修改 —— Frida 脚本
 * 由 scripts/rw_frida.py 通过 RPC 调用, 不单独运行。
 * 目标包名: com.corrodinggames.rts
 */

var candidates = [];
var freezeTimer = null;
var freezeValue = 0;
var freezeKind = 'int';

function packPattern(value, kind) {
    var buf = Memory.alloc(4);
    if (kind === 'float') {
        buf.writeFloat(Number(value));
    } else {
        buf.writeU32(Number(value) >>> 0);
    }
    var raw = new Uint8Array(buf.readByteArray(4));
    var out = '';
    for (var i = 0; i < raw.length; i++) {
        var h = raw[i].toString(16);
        out += (h.length < 2 ? '0' + h : h) + (i === raw.length - 1 ? '' : ' ');
    }
    return out;
}

function sameValue(addr, value, kind) {
    try {
        if (kind === 'float') {
            var v = addr.readFloat();
            var t = Number(value);
            return Math.abs(v - t) <= Math.max(0.001, Math.abs(t) * 1e-4);
        }
        return addr.readU32() === (Number(value) >>> 0);
    } catch (e) {
        return false;
    }
}

function writeAt(addr, value, kind) {
    try {
        if (kind === 'float') {
            addr.writeFloat(Number(value));
        } else {
            addr.writeU32(Number(value) >>> 0);
        }
        return true;
    } catch (e) {
        return false;
    }
}

rpc.exports = {
    scan: function (value, kind) {
        kind = kind || 'int';
        freezeKind = kind;
        var pattern = packPattern(value, kind);
        var seen = {};
        candidates = [];
        var ranges = Process.enumerateRanges('rw-');
        var CHUNK = 16 * 1024 * 1024;
        for (var i = 0; i < ranges.length; i++) {
            var base = ranges[i].base;
            var size = ranges[i].size;
            var off = 0;
            while (off < size) {
                var len = Math.min(CHUNK, size - off);
                try {
                    var hits = Memory.scanSync(base.add(off), len, pattern);
                    for (var j = 0; j < hits.length; j++) {
                        var key = hits[j].address.toString();
                        if (!seen[key]) {
                            seen[key] = true;
                            candidates.push(hits[j].address);
                        }
                    }
                } catch (e) {
                    /* 不可读区域跳过 */
                }
                off += Math.max(1, len - 3);
            }
        }
        return candidates.length;
    },

    refine: function (value, kind) {
        kind = kind || 'int';
        freezeKind = kind;
        var keep = [];
        for (var i = 0; i < candidates.length; i++) {
            if (sameValue(candidates[i], value, kind)) {
                keep.push(candidates[i]);
            }
        }
        candidates = keep;
        return candidates.length;
    },

    write: function (value, kind) {
        kind = kind || 'int';
        freezeKind = kind;
        var ok = 0;
        for (var i = 0; i < candidates.length; i++) {
            if (writeAt(candidates[i], value, kind)) ok++;
        }
        return ok;
    },

    freeze: function (value, kind) {
        kind = kind || 'int';
        freezeKind = kind;
        freezeValue = Number(value);
        if (freezeTimer !== null) {
            clearInterval(freezeTimer);
            freezeTimer = null;
        }
        var list = candidates.slice();
        freezeTimer = setInterval(function () {
            for (var i = 0; i < list.length; i++) {
                writeAt(list[i], freezeValue, freezeKind);
            }
        }, 100);
        return list.length;
    },

    unfreeze: function () {
        if (freezeTimer !== null) {
            clearInterval(freezeTimer);
            freezeTimer = null;
            return true;
        }
        return false;
    },

    count: function () {
        return candidates.length;
    },

    addresses: function (limit) {
        var n = Math.min(candidates.length, limit || 20);
        var out = [];
        for (var i = 0; i < n; i++) out.push(candidates[i].toString());
        return out;
    }
};
