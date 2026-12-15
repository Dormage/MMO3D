package com.example.mmo.protocol;

import java.util.Arrays;

public final class Packet {
    private final PacketHeader header;
    private final byte[] payload;

    public Packet(PacketHeader header, byte[] payload) {
        if (header == null) {
            throw new IllegalArgumentException("header is required");
        }
        if (payload == null) {
            throw new IllegalArgumentException("payload is required");
        }
        if (header.length() != PacketHeader.HEADER_SIZE + payload.length) {
            throw new IllegalArgumentException("header length does not match payload size");
        }
        this.header = header;
        this.payload = Arrays.copyOf(payload, payload.length);
    }

    public static Packet create(int sequence, MessageType messageType, byte[] payload) {
        if (payload == null) {
            throw new IllegalArgumentException("payload is required");
        }
        int length = PacketHeader.HEADER_SIZE + payload.length;
        int checksum = PacketChecksum.calculate(payload, messageType.value(), sequence);
        PacketHeader header = new PacketHeader(length, sequence, messageType, checksum);
        return new Packet(header, payload);
    }

    public PacketHeader header() {
        return header;
    }

    public byte[] payload() {
        return Arrays.copyOf(payload, payload.length);
    }
}
