import { PlatformPressable } from '@react-navigation/elements';
import * as Haptics from 'expo-haptics';
import { Tabs } from 'expo-router';
import { ComponentProps } from 'react';
import { Platform } from 'react-native';

// Infer tabBarButton props directly from Tabs.Screen to avoid RN 0.88 ColorValue (nullable)
// type mismatches between expo-router's bundled bottom-tabs and @react-navigation/bottom-tabs.
type TabScreenOptions = Exclude<
  ComponentProps<typeof Tabs.Screen>['options'],
  Function | undefined
>;
type HapticTabProps = Parameters<NonNullable<TabScreenOptions['tabBarButton']>>[0];

export function HapticTab({ pressColor, hoverEffect, ...props }: HapticTabProps) {
  return (
    <PlatformPressable
      {...props}
      pressColor={typeof pressColor === 'string' ? pressColor : undefined}
      hoverEffect={
        hoverEffect
          ? {
              ...hoverEffect,
              color: typeof hoverEffect.color === 'string' ? hoverEffect.color : undefined,
            }
          : undefined
      }
      onPressIn={(ev) => {
        if (process.env.EXPO_OS === 'ios') {
          Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
          console.log('EXPO_OS:', process.env.EXPO_OS);
        }
        props.onPressIn?.(ev);
      }}
    />
  );
}
