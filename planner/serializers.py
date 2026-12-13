from rest_framework import serializers

class RoutePlanInputSerializer(serializers.Serializer):
    start = serializers.CharField(max_length=250)
    finish = serializers.CharField(max_length=250)
    max_range_miles = serializers.FloatField(default=500, min_value=1, max_value=500)
    mpg = serializers.FloatField(default=10, min_value=1, max_value=100)
    corridor_miles = serializers.FloatField(default=15, min_value=1, max_value=50)

    def validate_start(self, value):
        if len(value.strip()) < 3:
            raise serializers.ValidationError('Enter a valid US starting location.')
        return value.strip()

    def validate_finish(self, value):
        if len(value.strip()) < 3:
            raise serializers.ValidationError('Enter a valid US destination.')
        return value.strip()
