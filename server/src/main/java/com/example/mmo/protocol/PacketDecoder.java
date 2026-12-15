package com.example.mmo.protocol;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;

public final class PacketDecoder {
    public Packet decode(byte[] bytes) {
        if (bytes == null) {
            throw new ProtocolException("packet bytes are required");
        }
        if (bytes.length < PacketHeader.MIN_LENGTH) {
            throw new ProtocolException("packet length is smaller than header");
        }
        if (bytes.length > PacketHeader.MAX_LENGTH) {
            throw new ProtocolException("packet length exceeds maximum");
        }

        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        buffer.order(ByteOrder.BIG_ENDIAN);

        int length = readUint16(buffer);
        if (length < PacketHeader.MIN_LENGTH) {
            throw new ProtocolException("declared packet length is too small: " + length);
        }
        if (length > PacketHeader.MAX_LENGTH) {
            throw new ProtocolException("declared packet length exceeds maximum: " + length);
        }
        if (length != bytes.length) {
            throw new ProtocolException("declared packet length does not match actual size");
        }

        int sequence = readUint16(buffer);
        int messageTypeValue = readUint16(buffer);
        MessageType messageType = MessageType.fromValue(messageTypeValue);
        int checksum = readUint16(buffer);

        byte[] payload = new byte[length - PacketHeader.HEADER_SIZE];
        buffer.get(payload);

        int expectedChecksum = PacketChecksum.calculate(payload, messageType.value(), sequence);
        if (checksum != expectedChecksum) {
            throw new ProtocolException("invalid packet checksum");
        }

        PacketHeader header = new PacketHeader(length, sequence, messageType, checksum);
        return new Packet(header, payload);
    }

    public static int readUint8(ByteBuffer buffer) {
        requireRemaining(buffer, 1);
        return buffer.get() & 0xFF;
    }

    public static int readUint16(ByteBuffer buffer) {
        requireRemaining(buffer, 2);
        return buffer.getShort() & 0xFFFF;
    }

    public static long readUint32(ByteBuffer buffer) {
        requireRemaining(buffer, 4);
        return buffer.getInt() & 0xFFFF_FFFFL;
    }

    public static long readUint64(ByteBuffer buffer) {
        requireRemaining(buffer, 8);
        long value = buffer.getLong();
        if (value < 0) {
            throw new ProtocolException("uint64 value out of range");
        }
        return value;
    }

    public static int readInt32(ByteBuffer buffer) {
        requireRemaining(buffer, 4);
        return buffer.getInt();
    }

    public static String readString(ByteBuffer buffer) {
        int length = readUint16(buffer);
        if (length > PacketEncoder.MAX_STRING_BYTES) {
            throw new ProtocolException("string exceeds maximum byte length: " + length);
        }
        requireRemaining(buffer, length);
        byte[] bytes = new byte[length];
        buffer.get(bytes);
        return new String(bytes, StandardCharsets.UTF_8);
    }

    private static void requireRemaining(ByteBuffer buffer, int byteCount) {
        if (buffer.remaining() < byteCount) {
            throw new ProtocolException("not enough bytes remaining");
        }
    }
}
