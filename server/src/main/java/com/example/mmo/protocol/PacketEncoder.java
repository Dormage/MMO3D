package com.example.mmo.protocol;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;

public final class PacketEncoder {
    public static final int MAX_STRING_BYTES = 1024;

    public byte[] encode(Packet packet) {
        if (packet == null) {
            throw new IllegalArgumentException("packet is required");
        }

        byte[] payload = packet.payload();
        int length = PacketHeader.HEADER_SIZE + payload.length;
        if (length > PacketHeader.MAX_LENGTH) {
            throw new ProtocolException("Packet length exceeds maximum: " + length);
        }

        PacketHeader header = packet.header();
        int checksum = PacketChecksum.calculate(payload, header.messageType().value(), header.sequence());

        ByteBuffer buffer = ByteBuffer.allocate(length);
        buffer.order(ByteOrder.BIG_ENDIAN);
        writeUint16(buffer, length);
        writeUint16(buffer, header.sequence());
        writeUint16(buffer, header.messageType().value());
        writeUint16(buffer, checksum);
        buffer.put(payload);
        return buffer.array();
    }

    public static void writeUint8(ByteBuffer buffer, int value) {
        if (value < 0 || value > 0xFF) {
            throw new ProtocolException("uint8 value out of range: " + value);
        }
        buffer.put((byte) value);
    }

    public static void writeUint16(ByteBuffer buffer, int value) {
        if (value < 0 || value > 0xFFFF) {
            throw new ProtocolException("uint16 value out of range: " + value);
        }
        buffer.putShort((short) value);
    }

    public static void writeUint32(ByteBuffer buffer, long value) {
        if (value < 0 || value > 0xFFFF_FFFFL) {
            throw new ProtocolException("uint32 value out of range: " + value);
        }
        buffer.putInt((int) value);
    }

    public static void writeUint64(ByteBuffer buffer, long value) {
        if (value < 0) {
            throw new ProtocolException("uint64 value out of range: " + value);
        }
        buffer.putLong(value);
    }

    public static void writeInt32(ByteBuffer buffer, int value) {
        buffer.putInt(value);
    }

    public static void writeString(ByteBuffer buffer, String value) {
        if (value == null) {
            throw new ProtocolException("string value is required");
        }
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        if (bytes.length > MAX_STRING_BYTES) {
            throw new ProtocolException("string exceeds maximum byte length: " + bytes.length);
        }
        writeUint16(buffer, bytes.length);
        buffer.put(bytes);
    }
}
