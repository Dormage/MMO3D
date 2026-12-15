package com.example.mmo.protocol;

public final class PacketHeader {
    public static final int HEADER_SIZE = 8;
    public static final int MIN_LENGTH = HEADER_SIZE;
    public static final int MAX_LENGTH = 65535;

    private final int length;
    private final int sequence;
    private final MessageType messageType;
    private final int checksum;

    public PacketHeader(int length, int sequence, MessageType messageType, int checksum) {
        validateUint16("length", length);
        validateUint16("sequence", sequence);
        validateUint16("checksum", checksum);
        if (messageType == null) {
            throw new IllegalArgumentException("messageType is required");
        }
        this.length = length;
        this.sequence = sequence;
        this.messageType = messageType;
        this.checksum = checksum;
    }

    public int length() {
        return length;
    }

    public int sequence() {
        return sequence;
    }

    public MessageType messageType() {
        return messageType;
    }

    public int checksum() {
        return checksum;
    }

    private static void validateUint16(String fieldName, int value) {
        if (value < 0 || value > 0xFFFF) {
            throw new IllegalArgumentException(fieldName + " must fit in uint16");
        }
    }
}
