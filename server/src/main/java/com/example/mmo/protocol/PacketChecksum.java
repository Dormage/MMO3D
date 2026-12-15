package com.example.mmo.protocol;

public final class PacketChecksum {
    private PacketChecksum() {
    }

    public static int calculate(byte[] payload, int messageType, int sequence) {
        if (payload == null) {
            throw new IllegalArgumentException("payload is required");
        }
        int checksum = 0;
        for (byte payloadByte : payload) {
            checksum ^= payloadByte & 0xFF;
        }
        checksum ^= messageType & 0xFF;
        checksum ^= sequence & 0xFF;
        return checksum & 0xFFFF;
    }
}
