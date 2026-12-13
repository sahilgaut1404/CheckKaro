from rest_framework import serializers


class ChatbotSerializer(serializers.Serializer):

    message = serializers.CharField(
        max_length=1000,
        allow_blank=False,
        trim_whitespace=True,
        error_messages={
            "required": "Please enter a message.",
            "blank": "Message cannot be empty.",
            "max_length": "Message cannot exceed 1000 characters.",
        },
    )